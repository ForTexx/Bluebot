<?php
declare(strict_types=1);
// Fail closed: never substitute an offline database or an emulated PDO driver.
if (!extension_loaded('pdo_sqlite') || !in_array('sqlite', PDO::getAvailableDrivers(), true)) {
    fwrite(STDERR, "Required PHP extension pdo_sqlite is missing. Enable it before starting myBlueBot.\n");
    exit(1);
}
$db = new PDO('sqlite::memory:', null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
$db->exec("CREATE VIRTUAL TABLE test USING fts5(title, tokenize='unicode61 remove_diacritics 2')");
$insert = $db->prepare('INSERT INTO test VALUES (?)');
$insert->execute(['Vznik Země']);
$query = $db->prepare('SELECT title FROM test WHERE test MATCH ?');
$query->execute(['vznik zeme']);
if ($query->fetchColumn() !== 'Vznik Země') throw new RuntimeException('FTS5 verification failed');
echo 'PASS: PDO SQLite + FTS5, SQLite '.$db->query('SELECT sqlite_version()')->fetchColumn().PHP_EOL;
