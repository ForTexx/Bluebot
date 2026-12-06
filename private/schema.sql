PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS topics(id TEXT PRIMARY KEY, category TEXT NOT NULL, period TEXT NOT NULL, start_year INTEGER NOT NULL, end_year INTEGER NOT NULL, sources TEXT NOT NULL, wikidata TEXT);
CREATE TABLE IF NOT EXISTS articles(id INTEGER PRIMARY KEY, topic TEXT NOT NULL REFERENCES topics(id), lang TEXT NOT NULL, slug TEXT NOT NULL, title TEXT NOT NULL, date_label TEXT NOT NULL, body TEXT NOT NULL, aliases TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft', UNIQUE(topic,lang), UNIQUE(lang,slug));
CREATE VIRTUAL TABLE IF NOT EXISTS article_fts USING fts5(title, aliases, body, content='articles', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS ai AFTER INSERT ON articles BEGIN INSERT INTO article_fts(rowid,title,aliases,body) VALUES(new.id,new.title,new.aliases,new.body); END;
CREATE TRIGGER IF NOT EXISTS ad AFTER DELETE ON articles BEGIN INSERT INTO article_fts(article_fts,rowid,title,aliases,body) VALUES('delete',old.id,old.title,old.aliases,old.body); END;
CREATE TRIGGER IF NOT EXISTS au AFTER UPDATE ON articles BEGIN INSERT INTO article_fts(article_fts,rowid,title,aliases,body) VALUES('delete',old.id,old.title,old.aliases,old.body); INSERT INTO article_fts(rowid,title,aliases,body) VALUES(new.id,new.title,new.aliases,new.body); END;
CREATE TABLE IF NOT EXISTS editions(code TEXT PRIMARY KEY, url TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'discovered', checked TEXT);
CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY, started TEXT NOT NULL, finished TEXT, status TEXT NOT NULL, details TEXT);
