<?php
$chartLabels=[
'cs'=>['Historická časová osa','Vyberte období od vzniku vesmíru po současnost. Úseky nejsou v měřítku času.','Všechna období'],
'sk'=>['Historická časová os','Vyberte obdobie od vzniku vesmíru po súčasnosť. Úseky nie sú v mierke času.','Všetky obdobia'],
'en'=>['Historical timeline','Explore eras from the origin of the universe to the present. Segments are not to scale.','All eras'],
'pl'=>['Historyczna oś czasu','Wybierz epokę od powstania wszechświata do współczesności. Odcinki nie są w skali czasu.','Wszystkie epoki'],
'de'=>['Historische Zeitleiste','Entdecken Sie Epochen vom Ursprung des Universums bis heute. Abschnitte sind nicht maßstabsgetreu.','Alle Epochen'],
'uk'=>['Історична хронологія','Оберіть період від виникнення Всесвіту до сьогодення. Відрізки не відповідають масштабу часу.','Усі періоди']];
$chart=$chartLabels[$lang];
?>
<section class="history-graph" aria-labelledby="history-title"><div class="history-heading"><div><h2 id="history-title"><?=e($chart[0])?></h2><p><?=e($chart[1])?></p></div><a class="history-all" href="/<?=e($lang)?>/"><?=e($chart[2])?></a></div>
<nav class="history-bars history-axis" aria-label="<?=e($chart[0])?>">
<?php foreach($periods as $k=>$i):?>
<a class="history-era" href="/<?=e($lang)?>/period/<?=e($k)?>/" <?=$period===$k?'aria-current="page"':''?>><span class="history-dot" aria-hidden="true"></span><span class="history-era-name"><?=e($t[$i])?></span></a>
<?php endforeach;?></nav></section>
