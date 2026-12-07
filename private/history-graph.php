<?php
$chartLabels=[
'cs'=>['Historická časová osa','Procházejte všechny datované události od vzniku vesmíru po současnost. Úseky nejsou v měřítku času.','Všechna období'],
'sk'=>['Historická časová os','Prechádzajte všetky datované udalosti od vzniku vesmíru po súčasnosť. Úseky nie sú v mierke času.','Všetky obdobia'],
'en'=>['Historical timeline','Explore all dated events from the origin of the universe to the present. Segments are not to scale.','All eras'],
'pl'=>['Historyczna oś czasu','Przeglądaj wszystkie datowane wydarzenia od powstania wszechświata do współczesności. Odcinki nie są w skali czasu.','Wszystkie epoki'],
'de'=>['Historische Zeitleiste','Entdecken Sie alle datierten Ereignisse vom Ursprung des Universums bis heute. Abschnitte sind nicht maßstabsgetreu.','Alle Epochen'],
'uk'=>['Історична хронологія','Переглядайте всі датовані події від виникнення Всесвіту до сьогодення. Відрізки не відповідають масштабу часу.','Усі періоди']];
$chart=$chartLabels[$lang];
// Editorially selected milestones, not arbitrary catalogue items.
$milestones=['universe','solar-system','earth','life','great-oxidation','cretaceous-extinction','stone-tools','controlled-fire','homo-sapiens','agriculture','writing','athenian-democracy','silk-roads','magna-carta','jikji','gutenberg-printing','atlantic-contact','haiti-independence','periodic-table','wright-flight','penicillin','un-founded','apollo','smallpox-eradication','web','berlin-wall-fall'];
// Use the current paginated result set, not an unbounded query.
// Keep every dated article in the chronological view; unknown dates are never invented.
$history=array_values(array_filter($list,fn($event)=>isset($event['start_year'])&&is_numeric($event['start_year'])&&trim((string)$event['date_label'])!==''));
usort($history,fn($a,$b)=>[$a['start_year'],$a['end_year'],$a['topic']]<=>[$b['start_year'],$b['end_year'],$b['topic']]);
$groups=[];foreach($history as $event)$groups[$event['period']][]=$event;
?>
<section class="history-graph" aria-labelledby="history-title"><div class="history-heading"><div><h2 id="history-title"><?=e($chart[0])?></h2><p><?=e($chart[1])?></p></div><a class="history-all" href="/<?=e($lang)?>/"><?=e($chart[2])?></a></div>
<nav class="history-bars history-axis" aria-label="<?=e($chart[0])?>">
<?php foreach($periods as $k=>$i):?>
<a class="history-era" href="/<?=e($lang)?>/period/<?=e($k)?>/" <?=$period===$k?'aria-current="page"':''?>><span class="history-dot" aria-hidden="true"></span><span class="history-era-name"><?=e($t[$i])?></span></a>
<?php endforeach;?></nav>
<div class="milestone-track">
<?php foreach($periods as $k=>$i):if(empty($groups[$k])||isset($periods[$period])&&$period!==$k)continue;?>
<section class="milestone-era" aria-label="<?=e($t[$i])?>"><h3><?=e($t[$i])?></h3><ol>
<?php foreach($groups[$k] as $event):?><li class="<?=in_array($event['topic'],$milestones,true)?'major-milestone':''?>"><a href="<?=e(linkarticle($event))?>"><span class="milestone-date"><?=e($event['date_label'])?></span><strong><?=e($event['title'])?></strong><span class="milestone-arrow" aria-hidden="true">→</span></a></li><?php endforeach;?>
</ol></section><?php endforeach;?>
</div></section>
