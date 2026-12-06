# myBlueBot.com – zadání pro vytvoření a nasazení

Vytvoř černobílou webovou encyklopedii s vyhledávačem a chronologickým vyprávěním od vzniku vesmíru a Země až po současnost. Použij HTML, CSS, PHP, JavaScript a SQLite. Připrav aplikaci pro Namecheap a správu přes cPanel.

## Obsah a práce s Wikipedií

- Čerpej témata a vodítka ze všech jazykových vydání Wikipedie. Pro jejich přehled používej oficiální seznam projektů Wikimedia. Stejná témata propojuj podle identifikátoru Wikidata, kde je dostupný. Eviduj, která vydání byla skutečně zpracována.
- Historická a vědecká fakta ověřuj v nezávislých podkladech, například v archivech, muzeích, odborných publikacích a na stránkách vědeckých institucí. Pro dávkové zpracování používej datové sady, které tento způsob použití dovolují. Stahování, zpracování a aktualizace navrhni s ohledem na limity zdrojů a hostingu.
- Piš původní články z ověřených faktických poznámek. Pro každý článek vytvoř vlastní osnovu, nadpisy a vysvětlení souvislostí. Vynech převzaté pasáže, těsné parafráze, překlady cizích článků, převzaté tabulky a převzaté tvůrčí uspořádání. Jazykové verze vytvářej překladem vlastních článků myBlueBotu.
- Článek má titulek, datum nebo období, krátký úvod a stručné odstavce. Vysvětli, co se stalo, proč je to důležité a jak to souvisí s dalšími tématy. Rozlišuj přesná data, odhady a sporné výklady. U měnících se témat zobraz datum poslední obsahové aktualizace.
- V těle článku zobraz čistý text s běžnou interpunkcí, diakritikou a písmem daného jazyka. Odstraň wiki značky, citační čísla, poznámky, šablony, bibliografie, vložené odkazy na podklady a technické znaky. Podklady eviduj interně pro účely kontroly a oprav.
- Na samostatné lokalizované stránce **Použití obsahu** uveď pro původní články, ke kterým má provozovatel potřebná oprávnění: „Texty článků myBlueBot.com smíte bezplatně kopírovat, upravovat, překládat, zveřejňovat a používat i komerčně. O další souhlas žádat nemusíte.“ V patičce zobraz jediný odkaz na tuto stránku. Od přispěvatelů si před vydáním zajisti oprávnění k poskytnutí tohoto svolení.

## Časová osa, kategorie a jazyky

- Hlavní časová osa povede od vzniku vesmíru přes vznik Země, vývoj života, pravěk, starověk, středověk a moderní dějiny až do současnosti. Zahrň příběhy z různých částí světa.
- Umožni listovat články chronologicky, podle období a podle kategorií, například Vesmír a Země, Vývoj života, Civilizace, Věda a vynálezy a Kultura. Řazení musí správně pracovat s událostmi před naším letopočtem, intervaly i dobou před miliardami let.
- V článku přidej odkazy na předchozí a další článek, jeho kategorii, období a související témata. Používej stabilní pořadí při shodě časových údajů.
- První vydání rozhraní připrav v češtině, slovenštině, angličtině, polštině, němčině a ukrajinštině. Ukrajinštinu v přepínači označ jako UA a v URL a jazykových metadatech použij uk. Datový model navrhni pro další jazyky. Při přepnutí jazyka otevři stejný článek, pokud je jeho překlad publikovaný, jinak zobraz dostupné možnosti.

## Design, vyhledávání a hlas

- Použij bílé pozadí, černý text, šedé oddělovače, výrazné nadpisy a pohodlnou šířku řádků. Na titulní stránku dej vyhledávač, časovou osu a kategorie. Přizpůsob vše mobilu, tabletu i počítači. Ovládání musí být přístupné klávesnicí a mít viditelné zvýraznění aktivního prvku.
- Pro fulltext použij SQLite FTS5. Hledej v titulcích, alternativních názvech a textu článků ve zvoleném jazyce. Podporuj dotazy s diakritikou i bez ní a filtry podle kategorie a období. Upřednostni přesnou shodu titulku. Hledání i navigace musí fungovat i s vypnutým JavaScriptem.
- Ke každému článku přidej tlačítko **Přečíst článek**. Použij syntézu řeči dostupnou v prohlížeči, vyber hlas podle jazyka článku a upřednostni odpovídající ženský hlas, pokud je k dispozici. Podporuj pozastavení, pokračování, ukončení a změnu rychlosti. Čti titulek a text článku. Při přechodu na jiný článek čtení zastav a při nedostupnosti hlasu zobraz srozumitelnou informaci.

## SEO a provoz

- Články, kategorie a období vykresluj v PHP jako HTML. Přidej stabilní URL s jazykovým prefixem, například /cs/clanky/vznik-zeme/, jedinečné titulky a popisy, canonical, hreflang mezi dostupnými překlady, XML sitemapu a robots.txt. Přidej strukturovaná data Article a BreadcrumbList a metadata Open Graph. Z indexace vyřaď výsledky vyhledávání a prázdné jazykové stránky.
- Používej PDO s parametrizovanými dotazy. Databázi, konfiguraci a importní soubory ulož mimo veřejný adresář. Ověř PDO SQLite a FTS5 na cílovém hostingu.
- Připrav dávkové importy, migrace schématu a cPanel cron pro přírůstkové aktualizace. Eviduj stav dávek a umožni opakované spuštění bez duplicit nebo přepsání schválených ručních úprav. Rozsáhlé zpracování proveď mimo sdílený hosting, pokud jeho limity nestačí.
- Dodej zdrojový kód, databázové migrace, redakční a importní postup, první ověřenou kolekci článků napříč časovou osou a instalační ZIP pro cPanel. Zahrň zálohování a postup návratu na předchozí verzi.
- Ověř hledání s diakritikou i bez ní, chronologické řazení, kategorie, jazyky, čtení, indexovatelné URL a rozložení na mobilu, tabletu i PC. Před nasazením zálohuj stávající web a databázi. Po nasazení na https://mybluebot.com ověř hlavní funkce přes HTTPS. Pokud chybí přístup k hostingu, dodej ověřený ZIP a konkrétní pokyny pro cPanel a stav nasazení výslovně uveď.
- Ve výsledku uveď počet ověřených a publikovaných článků podle jazyka, seznam zpracovaných vydání Wikipedie a stav nasazení. Úplné pokrytí vydání uveď až po ověření proti jejich oficiálnímu seznamu.
