FROM php:8.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends python3 libsqlite3-dev && rm -rf /var/lib/apt/lists/* \
    && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
    && a2enmod rewrite headers
WORKDIR /var/www/mybluebot
COPY public/ public/
COPY private/ private/
COPY bin/ bin/
COPY deploy/progress.html deploy/progress.json /tmp/mybluebot-progress/
RUN set -eu; if [ -s private/render-snapshot.sqlite ] && [ -s private/render-stats.json ]; then \
    python3 -c "import sqlite3,json; d=sqlite3.connect('private/render-snapshot.sqlite'); s=json.load(open('private/render-stats.json')); assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert d.execute(\"SELECT count(*) FROM articles WHERE status='published'\").fetchone()[0]==s['published_texts']; assert d.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]==s['catalogue_titles']; assert s['published_texts']>=150 and s['catalogue_titles']>=11780"; \
    cp private/config.render.php private/config.php \
    && php bin/require-sqlite.php \
    && cp private/render-snapshot.sqlite private/content.sqlite \
    && chown -R root:www-data private \
    && chmod 750 private && chmod 640 private/content.sqlite; \
    else \
    rm -rf public private bin; mkdir -p public; \
    cp /tmp/mybluebot-progress/progress.html public/index.html; \
    fi; \
    cp /tmp/mybluebot-progress/progress.html public/progress.html; \
    cp /tmp/mybluebot-progress/progress.json public/progress.json
COPY deploy/render-apache.conf /etc/apache2/sites-available/000-default.conf
RUN sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf
EXPOSE 10000
CMD ["apache2-foreground"]
