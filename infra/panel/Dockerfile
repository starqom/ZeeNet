# syntax=docker/dockerfile:1
# ZeeNet panel image: immutable application/vendor runtime and an isolated test target.
FROM composer@sha256:d301f89c4b4af25be5c735b80cac42e3caaa06c638006b10fa81ab39c4d92646 AS prod-vendor
WORKDIR /build
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --no-progress --prefer-dist --no-scripts --no-plugins --optimize-autoloader --ignore-platform-req=ext-pdo_pgsql --ignore-platform-req=ext-redis \
    && rm -rf /root/.cache/composer /root/.composer

FROM composer@sha256:d301f89c4b4af25be5c735b80cac42e3caaa06c638006b10fa81ab39c4d92646 AS test-vendor
WORKDIR /build
COPY composer.json composer.lock ./
RUN composer install --no-interaction --no-progress --prefer-dist --no-scripts --no-plugins --optimize-autoloader --ignore-platform-req=ext-pdo_pgsql --ignore-platform-req=ext-redis \
    && rm -rf /root/.cache/composer /root/.composer

FROM php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63 AS runtime-base
LABEL zeenet.panel.php_base="php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63" \
      zeenet.panel.composer_base="composer@sha256:d301f89c4b4af25be5c735b80cac42e3caaa06c638006b10fa81ab39c4d92646" \
      zeenet.panel.pecl_redis="redis-6.3.0"
RUN set -eux; \
    apk add --no-cache libpq su-exec; \
    apk add --no-cache --virtual .build-deps $PHPIZE_DEPS libpq-dev; \
    docker-php-ext-install -j"$(nproc)" pdo_pgsql; \
    pecl install redis-6.3.0; \
    docker-php-ext-enable redis; \
    apk del --no-network .build-deps; \
    rm -rf /tmp/pear /tmp/pecl* /var/cache/apk/*; \
    rm -f /usr/local/bin/pecl /usr/local/bin/pear /usr/local/bin/peardev \
        /usr/local/bin/phar /usr/local/bin/phar.phar /usr/local/bin/phpize \
        /usr/local/bin/php-config /usr/local/bin/docker-php-ext-configure \
        /usr/local/bin/docker-php-ext-enable /usr/local/bin/docker-php-ext-install \
        /usr/local/bin/docker-php-source; \
    rm -rf /usr/local/include/php /usr/local/lib/php/build /usr/local/lib/php/PEAR \
        /usr/local/lib/php/Archive /usr/local/lib/php/Console /usr/local/lib/php/OS \
        /usr/local/lib/php/Structures /usr/local/lib/php/XML /usr/local/lib/php/data \
        /usr/local/lib/php/doc /usr/local/lib/php/test /usr/local/lib/php/.channels \
        /usr/local/lib/php/.registry /usr/local/lib/php/.depdb \
        /usr/local/lib/php/.depdblock /usr/local/lib/php/.filemap \
        /usr/local/lib/php/.lock /usr/local/lib/php/PEAR.php \
        /usr/local/lib/php/System.php /usr/local/lib/php/pearcmd.php \
        /usr/local/lib/php/peclcmd.php
RUN rm -rf /sbin/apk /lib/apk /etc/apk /usr/share/apk \
    && ! command -v apk >/dev/null 2>&1
COPY infra/panel/zz-zn-panel.ini /usr/local/etc/php/conf.d/zz-zn-panel.ini
COPY infra/php/conf/zz-zn-fpm.conf /usr/local/etc/php-fpm.d/zz-zn-fpm.conf
COPY infra/php/healthcheck.php /usr/local/bin/zn-healthcheck.php
COPY infra/panel/entrypoint.sh /usr/local/bin/zn-panel-entrypoint
RUN chmod 0755 /usr/local/bin/zn-panel-entrypoint

FROM runtime-base AS app
WORKDIR /srv/zeenet
COPY --from=prod-vendor /build/vendor /srv/zeenet/vendor
COPY app /srv/zeenet/app
COPY bootstrap /srv/zeenet/bootstrap
COPY config /srv/zeenet/config
COPY database /srv/zeenet/database
COPY public /srv/zeenet/public
COPY routes /srv/zeenet/routes
COPY artisan /srv/zeenet/artisan
COPY composer.json composer.lock /srv/zeenet/
COPY infra/smoke/public/index.php /srv/zeenet/public/status.php
RUN set -eux; \
    rm -rf /srv/zeenet/bootstrap/cache; \
    mkdir -p /srv/zeenet/bootstrap/cache; \
    mkdir -p /srv/zeenet/storage/framework/cache/data /srv/zeenet/storage/framework/sessions /srv/zeenet/storage/framework/views /srv/zeenet/storage/framework/testing /srv/zeenet/storage/logs /srv/zeenet/storage/app/private; \
    chown -R www-data:www-data /srv/zeenet/storage; \
    chmod 0750 /srv/zeenet/storage; \
    find /srv/zeenet/app /srv/zeenet/config /srv/zeenet/routes /srv/zeenet/database /srv/zeenet/public /srv/zeenet/bootstrap /srv/zeenet/vendor -type d -exec chmod 0755 {} +; \
    find /srv/zeenet/app /srv/zeenet/config /srv/zeenet/routes /srv/zeenet/database /srv/zeenet/public /srv/zeenet/bootstrap /srv/zeenet/vendor -type f -exec chmod 0644 {} +; \
    chmod 0755 /srv/zeenet/artisan
ENV ZN_APP_DIR=/srv/zeenet
LABEL zeenet.panel.target="app"
ENTRYPOINT ["/usr/local/bin/zn-panel-entrypoint"]
CMD ["php-fpm"]

FROM app AS test
LABEL zeenet.panel.target="test"
RUN rm -rf /srv/zeenet/vendor
COPY --from=test-vendor /build/vendor /srv/zeenet/vendor
COPY tests /srv/zeenet/tests
COPY phpunit.xml /srv/zeenet/phpunit.xml
RUN chmod -R a+rX /srv/zeenet/vendor /srv/zeenet/tests /srv/zeenet/phpunit.xml
