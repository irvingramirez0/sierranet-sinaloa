<?php
/*
 * SierraNet — Regenera el filtro pf desde config.xml de forma forzada.
 *
 * Hallazgo: filter_configure() en pfSense 2.7 lee la config en memoria
 * ($config), que puede estar desincronizada del config.xml en disco tras
 * una edición por CLI. Aquí se fuerza parse_config() primero y se llama a
 * filter_configure_sync() si existe, y si no, se ejecuta /etc/rc.filter_configure_sync.
 *
 * Uso: php -f /mnt/cd/ff.php
 */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');
require_once('interfaces.inc');
require_once('filter.inc');
require_once('services.inc');

echo "FF-START\n";

// 1. Forzar la recarga de config.xml en la memoria global.
unset($GLOBALS['config']);
parse_config(true);
global $config;
echo "  lan.if = " . ($config['interfaces']['lan']['if'] ?? '?') . "\n";
echo "  opt1.if = " . ($config['interfaces']['opt1']['if'] ?? '?') . "\n";

// 2. Reconfigurar interfaces
interfaces_configure();
echo "IF-OK\n";

// 3. Regenerar el filtro con las funciones disponibles
$done = [];
foreach (['filter_configure_sync', 'filter_configure'] as $fn) {
    if (function_exists($fn)) {
        $fn();
        $done[] = $fn;
    }
}
echo "FILTER: " . implode(',', $done) . "\n";

// 4. Aplicar al kernel
exec('/sbin/pfctl -f /tmp/rules.debug 2>&1', $out, $rc);
echo "PFCTL-RC: $rc\n";

// 5. Mostrar las reglas de em7
$rules = shell_exec('/sbin/pfctl -s rules 2>&1');
$n = 0;
foreach (explode("\n", (string)$rules) as $l) {
    if (str_contains($l, 'em7') || str_contains($l, 'LAN')) {
        echo "  " . substr(trim($l), 0, 120) . "\n";
        if (++$n > 12) break;
    }
}
echo "FF-END\n";
