FROM php:8.4-apache
RUN apt-get update && apt-get install -y --no-install-recommends python3 libsqlite3-dev && rm -rf /var/lib/apt/lists/* \
    && (php -m | grep -qx pdo_sqlite || docker-php-ext-install pdo_sqlite) \
    && a2enmod rewrite headers
WORKDIR /var/www/mybluebot
COPY public/index.php public/translation-progress.php public/.htaccess public/
COPY public/assets/style.css public/assets/voice.js public/assets/progress-live.js public/assets/privacy.js public/assets/suggest.js public/assets/
COPY private/i18n.php private/privacy.php private/history-graph.php private/config.render.php private/render-snapshot.sqlite private/render-stats.json private/
COPY bin/require-sqlite.php bin/import_chatgpt_articles.py bin/
COPY private/chatgpt-articles.json private/
COPY public/assets/history/ public/assets/history/
COPY private/article-images.json private/
COPY private/category-expansion.json private/translation-progress.json private/
RUN set -eu; \
    python3 bin/import_chatgpt_articles.py; \
    python3 -c "import sqlite3,json; d=sqlite3.connect('private/render-snapshot.sqlite'); s=json.load(open('private/render-stats.json')); assert s['schema_version']==2 and s['public_only'] is True; assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; assert not d.execute('PRAGMA foreign_key_check').fetchall(); assert d.execute(\"SELECT count(*) FROM articles WHERE status='published'\").fetchone()[0]==s['published_texts']>=156; assert d.execute('SELECT count(*) FROM topics').fetchone()[0]==s['topic_count']; assert d.execute(\"SELECT count(*) FROM sqlite_master WHERE name LIKE 'rewrite_%' OR name LIKE 'editorial_%' OR name LIKE 'wiki_%'\").fetchone()[0]==0; assert d.execute(\"SELECT count(*) FROM topics WHERE sources<>'' OR wikidata IS NOT NULL\").fetchone()[0]==0; assert d.execute(\"SELECT count(*) FROM articles WHERE status<>'published'\").fetchone()[0]==0"; \
    cp private/config.render.php private/config.php \
    && php bin/require-sqlite.php \
    && mv private/render-snapshot.sqlite private/content.sqlite \
    && rm -f private/render-stats.json private/config.render.php \
    && chown -R root:www-data private \
    && chmod 750 private && chmod 640 private/content.sqlite
COPY deploy/render-apache.conf /etc/apache2/sites-available/000-default.conf
RUN sed -i 's/^Listen 80$/Listen 10000/' /etc/apache2/ports.conf
EXPOSE 10000
CMD ["apache2-foreground"]
