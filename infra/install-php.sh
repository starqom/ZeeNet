#!/usr/bin/env bash
# Expose dependency manifests and vendor only. Do not mount Git or runtime secrets.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p vendor
root="$(pwd -W 2>/dev/null || pwd)"
export MSYS_NO_PATHCONV=1
image="composer@sha256:d301f89c4b4af25be5c735b80cac42e3caaa06c638006b10fa81ab39c4d92646"
composer_run() {
    docker run --rm --workdir /work \
        --mount "type=bind,source=$root/composer.json,target=/work/composer.json,readonly" \
        --mount "type=bind,source=$root/composer.lock,target=/work/composer.lock,readonly" \
        --mount "type=bind,source=$root/vendor,target=/work/vendor" \
        "$image" --no-plugins --no-scripts --no-interaction "$@"
}
composer_run validate --strict --no-check-publish
composer_run audit --locked
# These extensions live in PHP-FPM. The panel launcher checks both before migration.
composer_run install --prefer-dist --no-progress --ignore-platform-req=ext-redis --ignore-platform-req=ext-pdo_pgsql
