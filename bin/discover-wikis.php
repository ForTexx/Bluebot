<?php
// Discovers the official Wikipedia project list. It does not import articles.
if(PHP_SAPI!=='cli')exit(1);
$dir=dirname(__DIR__).'/private';$c=require $dir.'/config.php';
if(empty($c['wikimedia_user_agent']))throw new RuntimeException('Configure an identifying Wikimedia User-Agent with contact information.');
$ctx=stream_context_create(['http'=>['timeout'=>30,'header'=>'User-Agent: '.$c['wikimedia_user_agent']."\r\nAccept: application/json\r\n"]]);
$url='https://meta.wikimedia.org/w/api.php?action=sitematrix&format=json&formatversion=2';
$raw=file_get_contents($url,false,$ctx);if($raw===false)throw new RuntimeException('Wikimedia list unavailable');$matrix=json_decode($raw,true,512,JSON_THROW_ON_ERROR)['sitematrix'];
$db=new PDO('sqlite:'.$c['db'],null,null,[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);$db->exec('PRAGMA busy_timeout=5000');$stmt=$db->prepare("INSERT INTO editions(code,url,checked) VALUES(?,?,date('now')) ON CONFLICT(code) DO UPDATE SET url=excluded.url,checked=excluded.checked");$db->beginTransaction();$n=0;foreach($matrix as $group){if(!is_array($group)||!isset($group['code'],$group['site']))continue;foreach($group['site'] as $site){if(($site['code']??'')!=='wiki'||isset($site['closed'])||isset($site['private']))continue;$stmt->execute([$group['code'],$site['url']]);$n++;}}if($n<100){$db->rollBack();throw new RuntimeException('Unexpected incomplete list');}$db->commit();echo "$n editions discovered; none marked processed by this command.\n";
