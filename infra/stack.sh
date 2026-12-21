#!/usr/bin/env bash
# ZeeNet V5 P0-04 minimal Docker Compose lifecycle wrapper (Windows Git Bash + Linux).
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$INFRA_DIR/.." && pwd)"
ENV_NAME="${ZN_ENV:-dev}"
COMMAND=""
declare -a EXTRA_ARGS=()

usage() {
    cat <<'EOF'
Usage: infra/stack.sh [--env dev|test|staging] <command> [args...]

Environment profiles (single compose.yaml, separate project/volumes/secrets):
  dev      local development, 127.0.0.1:8282 (default)
  test     deterministic tests, 127.0.0.1:18080
  staging  shared staging definition, 0.0.0.0:18282 (not deployed in P0-04)

Commands:
  init      Create missing ignored secret files for the selected environment
  config    Validate/render the resolved Compose configuration (extra args passed to compose config)
  start     Start the stack and wait for all health checks (builds the PHP image if absent)
  stop      Stop containers without removing containers, networks, images, or named volumes
  restart   Stop, then start and wait for all health checks
  status    Show container status for the selected environment
  (config, status, and stop do not create or modify secret files)

Examples:
  ./infra/stack.sh --env test start
  ./infra/stack.sh status
  ZN_ENV=staging ./infra/stack.sh --env staging config --quiet
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --env)
            [[ $# -ge 2 ]] || { echo "ERROR: --env requires dev, test, or staging" >&2; exit 2; }
            ENV_NAME="$2"
            shift 2
            ;;
        --env=*)
            ENV_NAME="${1#*=}"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            if [[ -z "$COMMAND" ]]; then
                COMMAND="$1"
                shift
            else
                EXTRA_ARGS+=("$1")
                shift
            fi
            ;;
    esac
done

case "$ENV_NAME" in
    dev|test|staging) ;;
    live) [[ "$COMMAND" == init ]] || { echo "Use panel.sh live" >&2; exit 2; } ;;
    *) echo "ERROR: unknown environment '$ENV_NAME' (expected dev, test, or staging)" >&2; exit 2 ;;
esac

PROFILE="$INFRA_DIR/env/${ENV_NAME}.env"
if [[ "$ENV_NAME" == live ]]; then PROFILE+=".example"; fi
[[ -f "$PROFILE" ]] || { echo "ERROR: profile not found: $PROFILE" >&2; exit 2; }

if [[ -z "$COMMAND" ]]; then
    usage >&2
    exit 2
fi

profile_value() {
    local key="$1" line
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            ''|\#*) continue ;;
        esac
        if [[ "$line" == "$key="* ]]; then
            printf '%s' "${line#*=}"
            return 0
        fi
    done < "$PROFILE"
    return 1
}

SECRETS_DIR_VALUE="$(profile_value ZN_SECRETS_DIR || true)"
SECRETS_DIR_VALUE="${SECRETS_DIR_VALUE:-./secrets/$ENV_NAME}"
case "$SECRETS_DIR_VALUE" in
    /*) SECRETS_DIR="$SECRETS_DIR_VALUE" ;;
    ./*) SECRETS_DIR="$INFRA_DIR/${SECRETS_DIR_VALUE#./}" ;;
    *) SECRETS_DIR="$INFRA_DIR/$SECRETS_DIR_VALUE" ;;
esac

compose() {
    (
        # Profile files are the single source of truth; ambient ZN_* shell values must not override them.
        unset ZN_ENV ZN_PROJECT_NAME ZN_HTTP_BIND ZN_HTTP_PORT ZN_SECRETS_DIR ZN_DB_NAME ZN_DB_USER
        ZN_SOURCE_REVISION="$(git -C "$REPO_DIR" rev-parse --verify HEAD 2>/dev/null || echo unknown)"
        if [[ "$ZN_SOURCE_REVISION" != unknown ]] && ! git -C "$REPO_DIR" diff --quiet HEAD -- infra; then
            ZN_SOURCE_REVISION+="-modified"
        fi
        export ZN_SOURCE_REVISION
        cd "$INFRA_DIR" && docker compose -p "zeenet-$ENV_NAME" --env-file "env/${ENV_NAME}.env" -f compose.yaml "$@"
    )
}

random_hex_24() {
    local value=""
    if command -v openssl >/dev/null 2>&1; then
        value="$(openssl rand -hex 24)"
    elif [[ -r /dev/urandom ]]; then
        value="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
    else
        echo "ERROR: no cryptographic random source available (openssl or /dev/urandom)" >&2
        return 1
    fi
    if [[ ! "$value" =~ ^[0-9a-f]{48}$ ]]; then
        echo "ERROR: failed to generate a 48-character hex secret" >&2
        return 1
    fi
    printf '%s' "$value"
}

write_secret_file() {
    local target="$1" value="$2" tmp="${1}.tmp.$$"
    printf '%s\n' "$value" > "$tmp"
    chmod 0444 "$tmp"
    mv -f "$tmp" "$target"
}

check_ignored_secret_paths() {
    git -C "$REPO_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 0
    local target
    for target in \
        "$SECRETS_DIR/postgres_password" \
        "$SECRETS_DIR/redis_password" \
        "$SECRETS_DIR/redis.conf"; do
        if ! git -C "$REPO_DIR" check-ignore -q -- "$target"; then
            echo "ERROR: secret path is not ignored by Git: $target" >&2
            return 1
        fi
    done
}

ensure_secrets() {
    # Validate every path before creating or changing modes on anything.
    check_ignored_secret_paths

    # Host protection comes from the 0700 directory. Files are 0444 because
    # Compose mounts file secrets as read-only host bind mounts that preserve
    # host UID/mode on Linux; non-root Redis and PHP-FPM users must read them.
    umask 077
    mkdir -p "$SECRETS_DIR"
    chmod 700 "$SECRETS_DIR" 2>/dev/null || true

    local key_file value
    for key_file in postgres_password redis_password; do
        if [[ ! -s "$SECRETS_DIR/$key_file" ]]; then
            value="$(random_hex_24)"
            write_secret_file "$SECRETS_DIR/$key_file" "$value"
        fi
        chmod 0444 "$SECRETS_DIR/$key_file" 2>/dev/null || true
    done

    local redis_conf_tmp="$SECRETS_DIR/redis.conf.tmp.$$"
    {
        cat "$INFRA_DIR/redis/redis.conf"
        printf '\nrequirepass %s\n' "$(cat "$SECRETS_DIR/redis_password")"
    } > "$redis_conf_tmp"
    chmod 0444 "$redis_conf_tmp"
    mv -f "$redis_conf_tmp" "$SECRETS_DIR/redis.conf"
}

cmd_start() {
    ensure_secrets
    compose up -d --wait --wait-timeout 180
}

cmd_stop() {
    compose stop --timeout 20
}

cmd_restart() {
    ensure_secrets
    compose stop --timeout 20
    compose up -d --wait --wait-timeout 180
}

cmd_status() {
    compose ps -a
}

cmd_config() {
    compose config "${EXTRA_ARGS[@]}"
}

cmd_init() {
    ensure_secrets
    printf 'Secrets ready for %s at %s (ignored by Git; values not shown).\n' "$ENV_NAME" "$SECRETS_DIR"
}

case "$COMMAND" in
    init)    [[ ${#EXTRA_ARGS[@]} -eq 0 ]] || { echo "ERROR: init takes no extra args" >&2; exit 2; }; cmd_init ;;
    config)  cmd_config ;;
    start)   [[ ${#EXTRA_ARGS[@]} -eq 0 ]] || { echo "ERROR: start takes no extra args" >&2; exit 2; }; cmd_start ;;
    stop)    [[ ${#EXTRA_ARGS[@]} -eq 0 ]] || { echo "ERROR: stop takes no extra args" >&2; exit 2; }; cmd_stop ;;
    restart) [[ ${#EXTRA_ARGS[@]} -eq 0 ]] || { echo "ERROR: restart takes no extra args" >&2; exit 2; }; cmd_restart ;;
    status)  [[ ${#EXTRA_ARGS[@]} -eq 0 ]] || { echo "ERROR: status takes no extra args" >&2; exit 2; }; cmd_status ;;
    *)
        echo "ERROR: unknown command '$COMMAND'" >&2
        usage >&2
        exit 2
        ;;
esac
