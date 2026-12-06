<?php
// Only for PHP's local development server.
$p=parse_url($_SERVER['REQUEST_URI'],PHP_URL_PATH);if(preg_match('~^/assets/[a-zA-Z0-9._-]+$~D',$p)&&is_file(__DIR__.$p))return false;
require __DIR__.'/index.php';
