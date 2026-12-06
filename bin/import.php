<?php
if(PHP_SAPI !== 'cli') {http_response_code(403); exit;}
$dir=dirname(__DIR__).'/private';
$config=is_file($dir.'/config.php')?require $dir.'/config.php':require $dir.'/config.example.php';
$db=new PDO('sqlite:'.$config['db'],null,null,[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
$db->exec('PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON;');
$db->exec(file_get_contents($dir.'/schema.sql'));
$rows=json_decode(file_get_contents($dir.'/seed.json'),true,512,JSON_THROW_ON_ERROR);
$db->prepare("INSERT INTO batches(started,status) VALUES(datetime('now'),'running')")->execute(); $batch=$db->lastInsertId();
try {$db->beginTransaction();
$t=$db->prepare('INSERT OR IGNORE INTO topics VALUES(?,?,?,?,?,?,?)');
$a=$db->prepare("INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) VALUES(?,?,?,?,?,?,?,date('now'),'published')");
foreach($rows as $r){$t->execute([$r['topic'],$r['category'],$r['period'],$r['start_year'],$r['end_year'],$r['source'],$r['wikidata']]);$a->execute([$r['topic'],$r['lang'],$r['slug'],$r['title'],$r['date_label'],$r['body'],$r['aliases']]);}
$db->commit();$db->prepare("UPDATE batches SET finished=datetime('now'),status='complete',details=? WHERE id=?")->execute([count($rows).' seed rows checked',$batch]);
echo "Import complete: ".count($rows)." seed rows checked\n";
} catch(Throwable $e){if($db->inTransaction())$db->rollBack();$db->prepare("UPDATE batches SET finished=datetime('now'),status='failed' WHERE id=?")->execute([$batch]);throw $e;}
