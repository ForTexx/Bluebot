FROM php:8.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends python3 libsqlite3-dev && rm -rf /var/lib/apt/lists/* \
    && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
    && a2enmod rewrite headers
WORKDIR /var/www/mybluebot
COPY public/ public/
COPY private/ private/
COPY bin/ bin/
RUN cp private/config.render.php private/config.php \
    && php bin/require-sqlite.php \
    && if [ -f private/render-snapshot.sqlite ]; then cp private/render-snapshot.sqlite private/content.sqlite; fi \
    && php bin/import.php \
    && python3 bin/restore_metadata.py \
    && python3 bin/catalog_index.py \
    && python3 bin/all_articles.py --db private/content.sqlite \
    && chown -R root:www-data private \
    && chmod 750 private && chmod 640 private/content.sqlite
COPY deploy/render-apache.conf /etc/apache2/sites-available/000-default.conf
RUN sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf
EXPOSE 10000
CMD ["apache2-foreground"]
