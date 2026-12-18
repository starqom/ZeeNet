# Minimal PHP-FPM runtime for the P0-04 smoke baseline (no Laravel/product code).
FROM php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63

RUN set -eux; \
    apk add --no-cache libpq; \
    apk add --no-cache --virtual .build-deps $PHPIZE_DEPS postgresql-dev; \
    docker-php-ext-install -j"$(nproc)" pdo_pgsql; \
    pecl install redis-6.3.0; \
    docker-php-ext-enable redis; \
    apk del --no-network .build-deps; \
    rm -rf /tmp/pear /tmp/pecl* /var/cache/apk/*

COPY conf/zz-zn.ini /usr/local/etc/php/conf.d/zz-zn.ini
COPY conf/zz-zn-fpm.conf /usr/local/etc/php-fpm.d/zz-zn-fpm.conf
COPY healthcheck.php /usr/local/bin/zn-healthcheck.php
