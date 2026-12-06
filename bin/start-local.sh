#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
php bin/require-sqlite.php
if [ ! -f private/config.php ]; then
  cp private/config.example.php private/config.php
fi
php bin/import.php
exec php -S 127.0.0.1:8081 -t public public/router.php
