<?php
$cookieLabels=[
'cs'=>['Soukromí a cookies','Web nepoužívá analytické ani reklamní cookies. Vaši volbu ukládáme pouze v tomto prohlížeči.','Rozumím','Nastavení soukromí','Zapomenout volbu'],
'sk'=>['Súkromie a cookies','Web nepoužíva analytické ani reklamné cookies. Vašu voľbu ukladáme iba v tomto prehliadači.','Rozumiem','Nastavenia súkromia','Zabudnúť voľbu'],
'en'=>['Privacy and cookies','This website uses no analytics or advertising cookies. Your choice is stored only in this browser.','Understood','Privacy settings','Forget choice'],
'pl'=>['Prywatność i pliki cookie','Witryna nie używa analitycznych ani reklamowych plików cookie. Twój wybór zapisujemy tylko w tej przeglądarce.','Rozumiem','Ustawienia prywatności','Zapomnij wybór'],
'de'=>['Datenschutz und Cookies','Diese Website verwendet keine Analyse- oder Werbe-Cookies. Ihre Auswahl wird nur in diesem Browser gespeichert.','Verstanden','Datenschutzeinstellungen','Auswahl vergessen'],
'uk'=>['Конфіденційність і файли cookie','Сайт не використовує аналітичні чи рекламні файли cookie. Ваш вибір зберігається лише в цьому браузері.','Зрозуміло','Налаштування конфіденційності','Забути вибір']];
$cl=$cookieLabels[$lang]??$cookieLabels['en'];
?>
<button type="button" class="cookie-settings" id="privacy-settings" hidden><?=e($cl[3])?></button>
<aside id="privacy-panel" class="cookie-panel" aria-labelledby="privacy-title" hidden>
<h2 id="privacy-title"><?=e($cl[0])?></h2><p><?=e($cl[1])?></p>
<div class="cookie-actions"><button type="button" id="privacy-ok"><?=e($cl[2])?></button><button type="button" class="secondary" id="privacy-reset"><?=e($cl[4])?></button></div>
</aside><script defer src="/assets/privacy.js?v=2"></script>
