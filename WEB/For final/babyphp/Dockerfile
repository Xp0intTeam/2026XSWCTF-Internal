FROM php:8.5.11-apache

# php2shell (CVE-2026-109618 / CVE-2026-109619) trigger configuration.
COPY conf/zz-override.ini /usr/local/etc/php/conf.d/zz-override.ini

# Small prefork pool (7 workers). The pinned chain pins MaxRequestWorkers - 1
# workers, so it expects --holders 6 here.
COPY conf/apache-prefork.conf /etc/apache2/conf-enabled/zz-p2s.conf

COPY src/ /var/www/html/
