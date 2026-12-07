<?php
// Ordered era histogram: equal-width periods intentionally not proportional to elapsed years.
$chartLabels=[
'cs'=>['Historický časový graf','Počet publikovaných článků podle období. Šířka období není v měřítku času.','Všechny články','článků'],
'sk'=>['Historický časový graf','Počet publikovaných článkov podľa obdobia. Šírka období nie je v mierke času.','Všetky články','článkov'],
'en'=>['Historical timeline','Published articles by era. Era widths are not proportional to elapsed time.','All articles','articles'],
'pl'=>['Historyczna oś czasu','Liczba opublikowanych artykułów według epok. Szerokości epok nie odpowiadają skali czasu.','Wszystkie artykuły','artykułów'],
'de'=>['Historische Zeitleiste','Veröffentlichte Artikel nach Epoche. Die Breite der Epochen ist nicht zeitmaßstäblich.','Alle Artikel','Artikel'],
'uk'=>['Історична хронологія','Кількість опублікованих статей за періодами. Ширина періодів не відповідає масштабу часу.','Усі статті','статей']];
$chart=$chartLabels[$lang];$counts=array_column(rows("SELECT t.period,count(*) AS total FROM articles a JOIN topics t ON t.id=a.topic WHERE a.status='published' AND a.lang=? GROUP BY t.period",[$lang]),'total','period');
$maximum=max(1,...array_values($counts?:[0]));
?>
<section class="history-graph" aria-labelledby="history-title"><div class="history-heading"><div><h2 id="history-title"><?=e($chart[0])?></h2><p><?=e($chart[1])?></p></div><a class="history-all" href="/<?=e($lang)?>/"><?=e($chart[2])?> · <?=array_sum($counts)?></a></div>
<nav class="history-bars" aria-label="<?=e($chart[0])?>">
<?php foreach($periods as $k=>$i):$n=(int)($counts[$k]??0);$height=(int)round(100*$n/$maximum);?>
<a class="history-era" href="/<?=e($lang)?>/period/<?=e($k)?>/" <?=$period===$k?'aria-current="page"':''?> aria-label="<?=e($t[$i].': '.$n.' '.$chart[3])?>">
<span class="history-number"><?=$n?></span><svg class="history-column" viewBox="0 0 100 104" preserveAspectRatio="none" aria-hidden="true"><rect class="history-column-bg" x="8" y="0" width="84" height="100" rx="3"/><rect class="history-column-fill" x="8" y="<?=100-$height?>" width="84" height="<?=$height?>" rx="3"/><path class="history-baseline" d="M0 102H100"/></svg><span class="history-era-name"><?=e($t[$i])?></span></a>
<?php endforeach;?></nav></section>
