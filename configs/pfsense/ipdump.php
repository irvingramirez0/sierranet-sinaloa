<?php
/* SierraNet — Volcado legible del direccionamiento IP real de pfSense.
 *
 * Uso (Shell de pfSense, opcion 8, con el ISO montado):
 *   php -f /mnt/cd/ipdump.php
 *
 * Imprime, en formato INVENTARIO, cada interfaz con su dispositivo, IP,
 * mascara, descripcion y si tiene DHCP. Es la fuente de verdad del mapeo:
 * sirve para detectar dos interfaces con la MISMA IP, que es un error que
 * pfSense acepta sin protestar y que rompe el enrutamiento de forma silenciosa.
 */
require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
$config = parse_config(true);

$ifaces = isset($config['interfaces']) ? $config['interfaces'] : array();
$rows = array();
foreach ($ifaces as $name => $if) {
    if (!is_array($if)) continue;
    $rows[] = array(
        'logical' => $name,
        'device'  => isset($if['if']) ? $if['if'] : '-',
        'ip'      => isset($if['ipaddr']) ? $if['ipaddr'] : '(dhcp/none)',
        'mask'    => isset($if['subnet']) ? $if['subnet'] : '-',
        'descr'   => isset($if['descr']) ? $if['descr'] : '',
        'dhcp'    => (isset($if['dhcpd']) && $if['dhcpd'] == 'on') ? 'SI' : 'no',
    );
}

echo "INVENTARIO_INICIO\n";
printf("%-8s %-8s %-16s %-5s %-4s %s\n", 'LOGICO','DISPOS.','IP','MASC','DHCP','DESCRIPCION');
foreach ($rows as $r) {
    printf("%-8s %-8s %-16s %-5s %-4s %s\n",
        $r['logical'], $r['device'], $r['ip'], $r['mask'], $r['dhcp'], $r['descr']);
}

/* Deteccion de colisiones: dos interfaces con la misma IP */
echo "\nCOLISIONES:\n";
$porIp = array();
foreach ($rows as $r) {
    if ($r['ip'] == '(dhcp/none)' || $r['ip'] == '') continue;
    if (!isset($porIp[$r['ip']])) $porIp[$r['ip']] = array();
    $porIp[$r['ip']][] = $r['device'] . '(' . $r['logical'] . ')';
}
$n = 0;
foreach ($porIp as $ip => $devs) {
    if (count($devs) > 1) {
        echo "  COLISION $ip en: " . implode(', ', $devs) . "\n";
        $n++;
    }
}
echo $n == 0 ? "  ninguna\n" : "  total: $n\n";

/* Pool DHCP por interfaz */
echo "\nRANGOS_DHCP:\n";
if (isset($config['dhcpd']) && is_array($config['dhcpd'])) {
    foreach ($config['dhcpd'] as $ifname => $d) {
        if (!is_array($d)) continue;
        $rango = isset($d['range']['from']) ? $d['range']['from'] . '-' . $d['range']['to'] : 'sin rango';
        $ifdev = isset($ifaces[$ifname]['if']) ? $ifaces[$ifname]['if'] : $ifname;
        echo "  " . $ifdev . " (" . $ifname . "): " . $rango . "\n";
    }
} else {
    echo "  ninguno\n";
}

/* Reservas estaticas DHCP (mapeo MAC->IP) */
echo "\nRESERVAS_DHCP:\n";
$resCount = 0;
if (isset($config['dhcpd']) && is_array($config['dhcpd'])) {
    foreach ($config['dhcpd'] as $ifname => $d) {
        if (!is_array($d) || !isset($d['staticmap'])) continue;
        foreach ($d['staticmap'] as $s) {
            $mac = isset($s['mac']) ? $s['mac'] : '?';
            $ip  = isset($s['ipaddr']) ? $s['ipaddr'] : '?';
            $hd  = isset($s['hostname']) ? $s['hostname'] : '';
            echo "  $mac -> $ip ($hd) en $ifname\n";
            $resCount++;
        }
    }
}
echo $resCount == 0 ? "  ninguna\n" : "  total: $resCount\n";

echo "\nGATEWAYS:\n";
if (isset($config['gateways']['gateway_item']) && is_array($config['gateways']['gateway_item'])) {
    foreach ($config['gateways']['gateway_item'] as $g) {
        echo "  " . $g['name'] . " -> " . $g['gateway'] . " (" . $g['interface'] . ")\n";
    }
} else {
    echo "  ninguno\n";
}
echo "INVENTARIO_FIN\n";
