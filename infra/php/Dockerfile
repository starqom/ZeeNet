# Minimal PHP-FPM runtime for the ZeeNet baseline (no Laravel/product code).
FROM php:8.5.14-fpm-alpine@sha256:4507451ecf88b13d3b00819654ed6e76e296253f618a8d84404761dcf8385a63

RUN set -eux; \
    apk add --no-cache libpq; \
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

COPY conf/zz-zn.ini /usr/local/etc/php/conf.d/zz-zn.ini
COPY conf/zz-zn-fpm.conf /usr/local/etc/php-fpm.d/zz-zn-fpm.conf
COPY healthcheck.php /usr/local/bin/zn-healthcheck.php
