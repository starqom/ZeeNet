#!/usr/bin/env bash
# Single-host application, local development and isolated tests.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
profile="${1:-dev}"
case "$profile" in
    dev)  export ZN_APP_ENV=local; port=8282 ;;
    test) export ZN_APP_ENV=testing; port=18080 ;;
    live) export ZN_APP_ENV=production; port=8282 ;;
    *) echo "Expected live, dev or test" >&2; exit 2 ;;
esac
shift || true
unset COMPOSE_PROFILES ZN_ENV ZN_PROJECT_NAME ZN_HTTP_BIND ZN_HTTP_PORT ZN_SECRETS_DIR ZN_DB_NAME ZN_DB_USER
collector_flags=()
outbox_flags=()
if [[ "$profile" == dev ]]; then collector_flags=(--profile dev-collector); fi
if [[ "$profile" == dev || "$profile" == live ]]; then outbox_flags=(--profile outbox); fi
export ZN_SOURCE_REVISION
ZN_SOURCE_REVISION="$(git rev-parse --verify HEAD)"
if [[ -n "$(git -C .. status --porcelain)" ]]; then ZN_SOURCE_REVISION+="-modified"; fi
profile_file="env/$profile.env"
extra=()
if [[ "$profile" == live ]]; then
    profile_file+=".example"
    extra=(-f compose.live.yaml)
fi
compose() { MSYS_NO_PATHCONV=1 docker compose -p "zeenet-$profile" --env-file "$profile_file" -f compose.yaml -f compose.panel.yaml "${extra[@]}" "$@"; }
case "${1:-start}" in
    start)
        [[ -f ../vendor/autoload.php ]] || { echo "Install Composer dependencies first" >&2; exit 1; }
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
        git check-ignore -q -- "$key"
        if [[ ! -s "$key" ]]; then
            umask 077
            value="$(openssl rand -base64 32)"
            (set -C; printf 'base64:%s\n' "$value" > "$key")
            chmod 0444 "$key"
        fi
        compose up -d --wait --wait-timeout 180
        compose exec -T -u www-data app php -r 'exit(extension_loaded("redis") && extension_loaded("pdo_pgsql") ? 0 : 1);'
        compose exec -T app sh -ec 'mkdir -p storage/framework/cache/data storage/framework/sessions storage/framework/views storage/framework/testing storage/logs storage/app/private && chown -R www-data:www-data storage'
        compose exec -T -u www-data app php artisan migrate --force
        if [[ ${#outbox_flags[@]} -gt 0 ]]; then
            # Worker/scheduler start only after the additive outbox migrations.
            compose "${outbox_flags[@]}" up -d --wait --wait-timeout 60 worker scheduler
        fi
        if [[ "$profile" == dev ]]; then
            compose "${collector_flags[@]}" up -d --wait collector
        fi
        curl --noproxy '*' --max-time 60 --fail --silent --show-error "http://127.0.0.1:$port/api/v1/ready" | grep -q '"status":"ready"'
        echo "Laravel ready on http://localhost:$port"
        ;;
    status) compose "${collector_flags[@]}" "${outbox_flags[@]}" ps ;;
    stop) compose "${collector_flags[@]}" "${outbox_flags[@]}" stop ;;
    test)
        [[ "$profile" == test ]] || exit 2
        compose exec -T -u www-data app php vendor/bin/phpunit --do-not-cache-result
        ;;
    *) echo "Usage: panel.sh live|dev|test start|status|stop|test" >&2; exit 2 ;;
esac
