#!/usr/bin/env bash
# Single-host application, local development and isolated tests.
# Runtime PHP roles run from versioned panel images (no host source bind mounts).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
repo_dir="$(cd .. && pwd)"
profile="${1:-dev}"
case "$profile" in
    dev)  profile_env=local; port=8282 ;;
    test) profile_env=testing; port=18080 ;;
    live) profile_env=production; port=8282 ;;
    *) echo "Expected live, dev or test" >&2; exit 2 ;;
esac
shift || true

unset COMPOSE_PROFILES ZN_ENV ZN_PROJECT_NAME ZN_HTTP_BIND ZN_HTTP_PORT ZN_SECRETS_DIR ZN_DB_NAME ZN_DB_USER \
    ZN_APP_ENV ZN_PANEL_IMAGE ZN_SOURCE_REVISION

allow_live=0
remaining=()
for arg in "$@"; do
    case "$arg" in
        --allow-live) allow_live=1 ;;
        *) remaining+=("$arg") ;;
    esac
done
set -- "${remaining[@]}"
command="${1:-start}"
if [[ $# -gt 0 ]]; then shift; fi

case "$command" in
    start|stop|update|recreate|rollback)
        if [[ "$profile" == live && "$allow_live" != 1 ]]; then
            echo "ERROR: live profile mutation requires --allow-live" >&2
            exit 2
        fi
        ;;
    status|build|verify-image|default-image|active-image) ;;
    test)
        [[ "$profile" == test ]] || { echo "ERROR: test command requires the isolated test profile" >&2; exit 2; }
        ;;
    *)
        echo "Usage: panel.sh live|dev|test start|status|stop|test|build|update|recreate|rollback|verify-image" >&2
        exit 2
        ;;
esac

export ZN_APP_ENV="$profile_env"
profile_file="env/$profile.env"
extra=()
if [[ "$profile" == live ]]; then
    profile_file+=".example"
    extra=(-f compose.live.yaml)
fi

panel_tool() {
    python -B "$repo_dir/tools/zn_panel.py" --repo "$repo_dir" "$@"
}

live_tool_args=()
if [[ "$profile" == live && "$allow_live" == 1 ]]; then
    live_tool_args=(--allow-live)
fi

ZN_SOURCE_REVISION="$(git -C "$repo_dir" rev-parse --verify HEAD)"
if [[ -n "$(git -C "$repo_dir" status --porcelain)" ]]; then ZN_SOURCE_REVISION+="-modified"; fi
export ZN_SOURCE_REVISION

image="$(panel_tool active-image --profile "$profile")"
export ZN_PANEL_IMAGE="$image"

collector_flags=()
outbox_flags=()
if [[ "$profile" == dev ]]; then collector_flags=(--profile dev-collector); fi
if [[ "$profile" == dev || "$profile" == live ]]; then outbox_flags=(--profile outbox); fi

compose() {
    MSYS_NO_PATHCONV=1 docker compose -p "zeenet-$profile" --env-file "$profile_file" \
        -f compose.yaml -f compose.panel.yaml "${extra[@]}" "$@"
}

ensure_secrets() {
    bash stack.sh --env "$profile" init
    if [[ "$profile" == live ]]; then
        [[ -f secrets/live/otp_defaults ]] || printf '{}\n' > secrets/live/otp_defaults
        [[ -f ../web/dist/index.html ]] || { echo "Build web first" >&2; exit 1; }
        if [[ ! -s secrets/live/setup_key ]]; then
            (umask 077; set -C; openssl rand -hex 32 > secrets/live/setup_key)
            chmod 0444 secrets/live/setup_key
        fi
    fi
    key="secrets/$profile/app_key"
    git -C "$repo_dir" check-ignore -q -- "infra/$key"
    if [[ ! -s "$key" ]]; then
        umask 077
        value="$(openssl rand -base64 32)"
        (set -C; printf 'base64:%s\n' "$value" > "$key")
        chmod 0444 "$key"
    fi
}

case "$command" in
    start)
        ensure_secrets
        panel_tool start --profile "$profile" "${live_tool_args[@]}"
        echo "Laravel ready on http://localhost:$port"
        ;;
    status)
        compose "${collector_flags[@]}" "${outbox_flags[@]}" ps -a
        ;;
    stop)
        compose "${collector_flags[@]}" "${outbox_flags[@]}" stop --timeout 20
        ;;
    test)
        panel_tool tests --profile "$profile"
        ;;
    build)
        panel_tool build --profile "$profile" "$@"
        ;;
    update)
        panel_tool update --profile "$profile" "${live_tool_args[@]}" "$@"
        ;;
    recreate)
        panel_tool recreate --profile "$profile" "${live_tool_args[@]}" "$@"
        ;;
    rollback)
        panel_tool rollback --profile "$profile" "${live_tool_args[@]}" "$@"
        ;;
    verify-image)
        panel_tool verify-image --profile "$profile" "$@"
        ;;
    default-image)
        panel_tool default-image --profile "$profile"
        ;;
    active-image)
        panel_tool active-image --profile "$profile"
        ;;
esac
