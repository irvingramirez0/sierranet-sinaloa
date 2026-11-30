<?php
/*
 * SierraNet — Regenera el filtro pf y las interfaces desde config.xml.
 * Este es el paso que faltaba: apply.php guardó el config pero nunca
 * recompiló filter.inc contra las interfaces reales (em7 = LAN_GESTION).
 *
 * Uso desde la shell de pfSense (ISO montado):
 *   php -f /mnt/cd/filter_sync.php
 */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');
require_once('interfaces.inc');
require_once('filter.inc');
require_once('services.inc');
require_once('openvpn.inc');

echo "=== SierraNet: regenerando filtro ===\n";

/* 1. Reconfigurar interfaces desde config.xml */
if (function_exists('interfaces_configure')) {
    interfaces_configure();
    echo "  interfaces_configure: OK\n";
}

/* 2. Recompilar el filtro completo */
$ok = false;
if (function_exists('filter_configure')) {
    filter_configure();
    $ok = true;
    echo "  filter_configure: OK\n";
}
if (function_exists('filter_configure_sync')) {
    filter_configure_sync();
    $ok = true;
    echo "  filter_configure_sync: OK\n";
}
if (!$ok) {
    echo "  ERROR: no hay funcion filter_configure\n";
}

/* 3. Aplicar cambios al kernel */
if (function_exists('filter_configure')) {
    echo "  --- reglas activas ---\n";
    $out = shell_exec('/sbin/pfctl -s rules 2>&1');
    $lines = explode("\n", trim((string)$out));
    $n = 0;
    foreach ($lines as $l) {
        if (strpos($l, 'pass in') !== false || strpos($l, 'block') !== false) {
            echo "  " . substr($l, 0, 110) . "\n";
            if (++$n > 25) { echo "  ...\n"; break; }
        }
    }
}

/* 4. Verificar interfaces */
echo "=== Interfaces ===\n";
foreach (config_get_path('interfaces', []) as $k => $ifc) {
    if (!empty($ifc['if'])) {
        echo "  {$k} -> {$ifc['if']} {$ifc['ipaddr']}\n";
    }
}
echo "=== LISTO ===\n";
