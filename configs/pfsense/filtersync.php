<?php
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');
require_once('interfaces.inc');
require_once('filter.inc');
require_once('services.inc');

echo "SYNC-START\n";
if (function_exists('interfaces_configure')) { interfaces_configure(); echo "IF-OK\n"; }
if (function_exists('filter_configure')) { filter_configure(); echo "FILTER-OK\n"; }
echo "SYNC-END\n";
