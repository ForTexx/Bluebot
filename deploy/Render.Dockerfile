FROM php:8.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends python3 libsqlite3-dev && rm -rf /var/lib/apt/lists/* \
    && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
    && a2enmod rewrite headers
WORKDIR /var/www/mybluebot
COPY public/index.php public/.htaccess public/
COPY public/assets/style.css public/assets/voice.js public/assets/privacy.js public/assets/suggest.js public/assets/
COPY private/i18n.php private/privacy.php private/history-graph.php private/config.render.php private/render-snapshot.sqlite private/render-stats.json private/
COPY bin/require-sqlite.php bin/
COPY private/seed.json /tmp/bluebot-seed.json
RUN set -eu; if [ -s private/render-snapshot.sqlite ] && [ -s private/render-stats.json ]; then \
    python3 -c "import sqlite3,json; d=sqlite3.connect('private/render-snapshot.sqlite'); s=json.load(open('private/render-stats.json')); assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert d.execute(\"SELECT count(*) FROM articles WHERE status='published'\").fetchone()[0]==s['published_texts']; assert d.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]==s['catalogue_titles']; assert s['published_texts']>=150 and s['catalogue_titles']>=11780"; \
    cp private/config.render.php private/config.php \
    && php bin/require-sqlite.php \
    && mv private/render-snapshot.sqlite private/content.sqlite \
    && python3 -c "import sqlite3,json; d=sqlite3.connect('private/content.sqlite'); rows=[r for r in json.load(open('/tmp/bluebot-seed.json')) if r['topic']=='universe']; assert len(rows)==6 and all(len(r['body'].split())>=300 for r in rows); d.executemany(\"UPDATE articles SET body=?,updated=date('now') WHERE topic=? AND lang=? AND status='published' AND body<>?\",[(r['body'],r['topic'],r['lang'],r['body']) for r in rows]); d.commit(); assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert d.execute(\"SELECT count(*) FROM articles WHERE topic='universe' AND status='published' AND length(body)>1500\").fetchone()[0]==6" \
    && rm -f /tmp/bluebot-seed.json \
    && rm -f private/render-stats.json private/config.render.php \
    && chown -R root:www-data private \
    && chmod 750 private && chmod 640 private/content.sqlite; \
    else exit 1; fi
COPY deploy/render-apache.conf /etc/apache2/sites-available/000-default.conf
RUN sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf
EXPOSE 10000
CMD ["apache2-foreground"]
