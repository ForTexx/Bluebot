<?php
$base=getenv('RENDER_EXTERNAL_URL')?:'https://mybluebot.com';
return ['base_url'=>rtrim($base,'/'),'db'=>__DIR__.'/content.sqlite','rights_confirmed'=>false,'wikimedia_user_agent'=>''];
