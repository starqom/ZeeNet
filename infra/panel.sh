#!/usr/bin/env bash
# Local development and isolated test only.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
profile="${1:-dev}"
case "$profile" in
    dev)  export ZN_APP_ENV=local; port=8282 ;;
    test) export ZN_APP_ENV=testing; port=18080 ;;
    *) echo "Expected dev or test" >&2; exit 2 ;;
esac
shift || true
unset COMPOSE_PROFILES ZN_ENV ZN_PROJECT_NAME ZN_HTTP_BIND ZN_HTTP_PORT ZN_SECRETS_DIR ZN_DB_NAME ZN_DB_USER
collector_flags=()
if [[ "$profile" == dev ]]; then collector_flags=(--profile dev-collector); fi
export ZN_SOURCE_REVISION
ZN_SOURCE_REVISION="$(git rev-parse --verify HEAD)"
if [[ -n "$(git -C .. status --porcelain)" ]]; then ZN_SOURCE_REVISION+="-modified"; fi
compose() { MSYS_NO_PATHCONV=1 docker compose -p "zeenet-$profile" --env-file "env/$profile.env" -f compose.yaml -f compose.panel.yaml "$@"; }
case "${1:-start}" in
    start)
        [[ -f ../vendor/autoload.php ]] || { echo "Install Composer dependencies first" >&2; exit 1; }
        bash stack.sh --env "$profile" init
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
        if [[ "$profile" == dev ]]; then
            compose "${collector_flags[@]}" up -d --wait collector
        fi
        curl --noproxy '*' --max-time 60 --fail --silent --show-error "http://127.0.0.1:$port/api/v1/ready" | grep -q '"status":"ready"'
        echo "Laravel ready on http://localhost:$port"
        ;;
    status) compose "${collector_flags[@]}" ps ;;
    stop) compose "${collector_flags[@]}" stop ;;
    test)
        [[ "$profile" == test ]] || exit 2
        compose exec -T -u www-data app php vendor/bin/phpunit --do-not-cache-result
        ;;
    *) echo "Usage: panel.sh dev|test start|status|stop|test" >&2; exit 2 ;;
esac
