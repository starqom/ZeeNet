#!/bin/sh
# Per-container runtime cache bootstrap, then drop to www-data for app roles.
set -eu
umask 077
ulimit -c 0 2>/dev/null || true

APP_DIR="${ZN_APP_DIR:-/srv/zeenet}"
CACHE_DIR="$APP_DIR/bootstrap/cache"
STORAGE_DIR="$APP_DIR/storage"

if [ ! -d "$CACHE_DIR" ] || [ ! -d "$APP_DIR" ]; then
    echo "panel runtime directories are missing" >&2
    exit 1
fi

if [ "$(id -u)" = "0" ]; then
    # tmpfs and first-use storage volumes are root-owned before bootstrap.
    if ! mkdir -p \
        "$STORAGE_DIR/framework/cache/data" \
        "$STORAGE_DIR/framework/sessions" \
        "$STORAGE_DIR/framework/views" \
        "$STORAGE_DIR/framework/testing" \
        "$STORAGE_DIR/logs" \
        "$STORAGE_DIR/app/private"; then
        echo "panel runtime storage directories cannot be created" >&2
        exit 1
    fi
    if ! chown -R www-data:www-data "$STORAGE_DIR" || ! chmod 0750 "$STORAGE_DIR"; then
        echo "panel runtime storage ownership cannot be secured" >&2
        exit 1
    fi
    chown www-data:www-data "$CACHE_DIR"
    chmod 0700 "$CACHE_DIR"
    rm -f "$CACHE_DIR"/*.php 2>/dev/null || true
    if ! su-exec www-data:www-data test -w "$STORAGE_DIR" || ! su-exec www-data:www-data test -w "$CACHE_DIR"; then
        echo "panel runtime directories are not writable by www-data" >&2
        exit 1
    fi
    run_www() { su-exec www-data:www-data "$@"; }
else
    if [ ! -w "$CACHE_DIR" ] || [ ! -w "$STORAGE_DIR" ]; then
        echo "panel runtime directories are not writable" >&2
        exit 1
    fi
    run_www() { "$@"; }
fi

# Fail closed: a runtime with missing secrets or invalid configuration must not serve.
run_www php "$APP_DIR/artisan" package:discover --no-interaction >/dev/null
run_www php "$APP_DIR/artisan" config:cache --no-interaction >/dev/null
run_www php "$APP_DIR/artisan" route:cache --no-interaction >/dev/null
if [ ! -s "$CACHE_DIR/config.php" ] || [ ! -s "$CACHE_DIR/packages.php" ] || [ ! -s "$CACHE_DIR/routes-v7.php" ] || [ ! -s "$CACHE_DIR/services.php" ]; then
    echo "panel runtime cache was not generated" >&2
    exit 1
fi

if [ "$(id -u)" = "0" ] && [ "${1:-}" != "php-fpm" ]; then
    exec su-exec www-data:www-data "$@"
fi
exec "$@"
