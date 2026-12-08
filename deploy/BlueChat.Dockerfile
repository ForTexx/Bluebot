# Separate Blue chat service; intentionally requires a checked release archive.
FROM php:8.3-apache AS unpack
COPY bluebot-release.zip /tmp/bluebot-release.zip
RUN apt-get update && apt-get install -y --no-install-recommends unzip && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /opt/release && unzip -q /tmp/bluebot-release.zip -d /opt/release \
 && test -f /opt/release/private/blue.sqlite && test -f /opt/release/health.php && test -f /opt/release/deploy/start.sh
FROM php:8.3-apache
RUN apt-get update && apt-get install -y --no-install-recommends libsqlite3-dev \
 && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
 && a2enmod headers rewrite && rm -rf /var/lib/apt/lists/*
WORKDIR /var/www/html
COPY --from=unpack /opt/release/index.php /opt/release/api.php /opt/release/legal.php /opt/release/health.php /opt/release/manifest.webmanifest /opt/release/offline.html /opt/release/robots.txt /opt/release/sitemap.xml /opt/release/sw.js ./
COPY --from=unpack /opt/release/assets/ ./assets/
COPY --from=unpack /opt/release/private/*.php ./private/
COPY --from=unpack /opt/release/private/blue.sqlite /opt/blue/seed.sqlite
COPY --from=unpack /opt/release/deploy/apache.conf /etc/apache2/sites-available/000-default.conf
COPY --from=unpack /opt/release/deploy/start.sh /usr/local/bin/blue-start
RUN chmod 755 /usr/local/bin/blue-start && mkdir -p /var/lib/blue && chown www-data:www-data /var/lib/blue \
 && sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf \
 && php -r '$p=new PDO("sqlite:/opt/blue/seed.sqlite");if($p->query("PRAGMA quick_check")->fetchColumn()!=="ok")exit(1);$p->query("SELECT count(*) FROM article_fts");'
ENV BLUE_DB=/var/lib/blue/blue.sqlite BLUE_FORCE_HTTPS=1
EXPOSE 10000
ENTRYPOINT ["/usr/local/bin/blue-start"]
CMD ["apache2-foreground"]
