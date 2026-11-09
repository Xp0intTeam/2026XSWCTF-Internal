# 锁 digest，保证构建可复现。
# 换 PHP 版本或基础镜像前，请按 README 第 4 节手工回归一遍。
ARG PHP_IMAGE=php:8.5-apache@sha256:974e3a920309308e1690ed607e6cc3061d6906f90cc8d30fe519daa48bccf101

# ─────────────────────── 编译阶段 ───────────────────────
# 只负责产出扩展的 .so，不带进最终镜像。
# pdo_sqlite 不用编 —— 官方镜像里它是静态编译进 PHP 的（php -m 可见）。
FROM ${PHP_IMAGE} AS builder

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libpng-dev libjpeg62-turbo-dev libwebp-dev libfreetype6-dev libsqlite3-dev \
 && docker-php-ext-configure gd --with-freetype --with-jpeg --with-webp \
 && docker-php-ext-install -j"$(nproc)" gd pdo_mysql \
 && rm -rf /var/lib/apt/lists/*

# ─────────────────────── 运行阶段 ───────────────────────
# 和编译阶段同一个基座，所以扩展目录名一致，可以直接整目录拷。
FROM ${PHP_IMAGE}

# gd 的动态依赖，用 ldd 逐条核过（Debian 13 / trixie 的包名，
# 注意 libpng 的 t64 命名，写成 libpng16-16 会装不上）
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libpng16-16t64 libjpeg62-turbo libwebp7 libfreetype6 \
      libbrotli1 libsharpyuv0 libbz2-1.0 zlib1g \
 && rm -rf /var/lib/apt/lists/* /var/cache/apt/*

COPY --from=builder /usr/local/lib/php/extensions/ /usr/local/lib/php/extensions/
COPY --from=builder /usr/local/etc/php/conf.d/docker-php-ext-gd.ini \
                    /usr/local/etc/php/conf.d/docker-php-ext-pdo_mysql.ini \
                    /usr/local/etc/php/conf.d/

# 站点根目录指向 public/
ENV APACHE_DOCUMENT_ROOT=/var/www/html/public
RUN sed -ri -e 's!/var/www/html!${APACHE_DOCUMENT_ROOT}!g' /etc/apache2/sites-available/*.conf \
 && sed -ri -e 's!/var/www/!${APACHE_DOCUMENT_ROOT}!g' /etc/apache2/apache2.conf /etc/apache2/conf-available/*.conf \
 && sed -ri 's!AllowOverride None!AllowOverride All!g' /etc/apache2/apache2.conf

# 题目安全配置：disable_functions + open_basedir
# 放在 conf.d 里，Apache(mod_php) 和 CLI 都会加载到
COPY ./php-security.ini /usr/local/etc/php/conf.d/zz-security.ini

# 站点源码（build/src/ → /var/www/html/）
COPY ./src/ /var/www/html/

# 建好运行时可写目录
RUN mkdir -p /var/www/html/app/data /var/www/html/public/uploads/avatars \
 && chown -R www-data:www-data /var/www/html/app/data /var/www/html/public/uploads

# 启动脚本：建库，然后把 flag 写到 /flag，写完从环境变量里抹掉
COPY --chmod=755 ./docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

WORKDIR /var/www/html
EXPOSE 80

# /flag 由 entrypoint 在启动时写入，镜像本身不含 flag
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["apache2-foreground"]
