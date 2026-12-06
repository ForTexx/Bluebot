FROM php:8.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends python3 libsqlite3-dev && rm -rf /var/lib/apt/lists/* \
    && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
    && a2enmod rewrite headers
WORKDIR /var/www/mybluebot
COPY public/ public/
COPY private/ private/
COPY bin/ bin/
RUN if [ -s private/render-snapshot.sqlite ] && [ -s private/render-stats.json ]; then \
    python3 -c "import sqlite3,json; d=sqlite3.connect('private/render-snapshot.sqlite'); s=json.load(open('private/render-stats.json')); assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert d.execute(\"SELECT count(*) FROM articles WHERE status='published'\").fetchone()[0]==s['published_texts']; assert d.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]==s['catalogue_titles']; assert s['published_texts']>=150 and s['catalogue_titles']>=11780"; \
    cp private/config.render.php private/config.php \
    && php bin/require-sqlite.php \
    && if [ -f private/render-snapshot.sqlite ]; then cp private/render-snapshot.sqlite private/content.sqlite; fi \
    && php bin/import.php \
    && python3 bin/restore_metadata.py \
    && python3 bin/catalog_index.py \
    && python3 bin/all_articles.py --db private/content.sqlite \
    && chown -R root:www-data private \
    && chmod 750 private && chmod 640 private/content.sqlite; \
    else \
    rm -rf public private bin; mkdir -p public; \
    printf '%s\n' '<!doctype html><html lang="cs"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>myBlueBot – příprava</title><body style="background:#071526;color:#fff;font:18px system-ui;padding:8vw"><h1>myBlueBot</h1><p>Encyklopedie se připravuje. Aplikace se zpřístupní po ověřeném dokončení datové dávky.</p></body></html>' > public/index.html; \
    fi
COPY deploy/render-apache.conf /etc/apache2/sites-available/000-default.conf
RUN sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf
EXPOSE 10000
CMD ["apache2-foreground"]
