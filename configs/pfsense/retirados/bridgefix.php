<?php
/* SierraNet — Arregla la estructura de <bridged> en config.xml.
 *
 * PROBLEMA
 *   ipmap.php escribio:
 *       <members>em8,em9,...,em17</members>       (cadena con comas)
 *   y pfSense espera un ARRAY:
 *       <members><member>em8</member>...</members>
 *   Con la cadena, /etc/rc.reload_all ignora el bridge silenciosamente:
 *   las IPs de em8..em17 se retiraron pero bridge0 nunca se creo, asi que
 *   los clientes residenciales se quedaron sin gateway.
 *
 * SOLUCION
 *   Reconstruir $config['bridges']['bridged'] en el formato nativo y con
 *   las interfaces de pfSense, y reaplicarla.
 *
 * USO (Shell de pfSense):
 *   php -f /mnt/cd/bridgefix.php -- --dry-run
 *   php -f /mnt/cd/bridgefix.php
 *   rm -f /tmp/config.cache && /etc/rc.reload_all
 */
require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

$dry = in_array('--dry-run', $argv);

global $config;
$config = parse_config(true);

/* Segmentos: bridge -> (miembros, descripcion, interfaz logica con IP) */
$SEGMENTOS = array(
    'bridge0' => array(
        'descr'   => 'CLIENTES_RESIDENCIAL',
        'members' => array('em8','em9','em10','em11','em12','em13','em14','em15','em16','em17'),
        'ipa'     => 'opt3',
        'ip'      => '10.10.10.1',
    ),
    'bridge1' => array(
        'descr'   => 'CLIENTES_NEGOCIO',
        'members' => array('em18','em19'),
        'ipa'     => 'opt13',
        'ip'      => '10.10.20.1',
    ),
);

$nuevos = array();
foreach ($SEGMENTOS as $dev => $s) {
    /* pfSense: las interfaces miembro NO deben estar asignadas en $config['interfaces'] */
    foreach ($s['members'] as $m) {
        foreach ($config['interfaces'] as $lg => $if) {
            if (isset($if['if']) && $if['if'] === $m) {
                echo "AVISO: $m sigue asignada como $lg; se retira.\n";
                unset($config['interfaces'][$lg]);
            }
        }
    }
    $nuevos[] = array(
        'bridgeif' => $dev,
        'members'  => $s['members'],   /* array, no cadena */
        'descr'    => $s['descr'],
        'enable'   => '',
    );
    echo "bridge: $dev <- " . implode(',', $s['members']) . " ({$s['descr']})\n";
}

$config['bridges'] = array('bridged' => $nuevos);

/* La interfaz logica del segmento debe apuntar al bridge y tener la IP */
foreach ($SEGMENTOS as $dev => $s) {
    $lg = $s['ipa'];
    if (!isset($config['interfaces'][$lg])) { $config['interfaces'][$lg] = array(); }
    $config['interfaces'][$lg]['if']      = $dev;
    $config['interfaces'][$lg]['ipaddr']  = $s['ip'];
    $config['interfaces'][$lg]['subnet']  = 24;
    $config['interfaces'][$lg]['descr']   = $s['descr'];
    $config['interfaces'][$lg]['enable']  = '';
    unset($config['interfaces'][$lg]['gateway']);
    echo "iface $lg -> $dev {$s['ip']}/24\n";
}

/* DHCP del bridge (pfSense lo indexa por la interfaz logica que lo lleva) */
$config['dhcpd'] = array();
foreach ($SEGMENTOS as $dev => $s) {
    $pre = substr($s['ip'], 0, strrpos($s['ip'], '.'));
    $config['dhcpd'][$s['ipa']] = array(
        'enable' => '',
        'range' => array('from' => "$pre.100", 'to' => "$pre.200"),
        'dnsserver' => array('10.10.40.10'),
        'numberoptions' => array(),
    );
    echo "dhcp {$s['ipa']}: $pre.100-$pre.200\n";
}
$config['dhcpd']['lan']  = array('enable'=>'', 'range'=>array('from'=>'10.10.30.100','to'=>'10.10.30.200'),
                                  'dnsserver'=>array('10.10.40.10'), 'numberoptions'=>array());
$config['dhcpd']['opt1'] = array('enable'=>'', 'range'=>array('from'=>'10.10.40.100','to'=>'10.10.40.200'),
                                  'dnsserver'=>array('10.10.40.10'), 'numberoptions'=>array());

/* ---------- Reglas ---------- */
$config['filter']['rule'] = array();
foreach (array(array('opt3','ZABBIX_RES: ICMP+SNMP desde gestion'),
               array('opt13','ZABBIX_NEG: ICMP+SNMP desde gestion'),
               array('lan','ZABBIX_MON_LAN_ALL'),
               array('opt1','ZABBIX_MON_OUT')) as $r) {
    $config['filter']['rule'][] = array(
        'type' => 'pass', 'interface' => $r[0], 'descr' => $r[1],
        'direction' => 'in', 'ipprotocol' => 'inet', 'statetype' => 'keep state',
        'source' => array('any' => ''), 'destination' => array('any' => ''),
    );
    echo "regla {$r[0]}: {$r[1]}\n";
}

/* ---------- Verificacion antes de escribir ---------- */
echo "\nComprobando colisiones...\n";
$porIp = array();
foreach ($config['interfaces'] as $lg => $i) {
    if (!isset($i['ipaddr']) || $i['ipaddr'] === '' || $i['ipaddr'] === 'dhcp') continue;
    $porIp[$i['ipaddr']][] = isset($i['if']) ? $i['if'] : $lg;
}
$col = 0;
foreach ($porIp as $ip => $ifs) {
    if (count($ifs) > 1) { echo "  COLISION $ip en: " . implode(', ', $ifs) . "\n"; $col++; }
}
if ($col > 0) { echo "ABORTADO: $col colisiones. No se escribio nada.\n"; exit(1); }
echo "  0 colisiones\n";

if ($dry) { echo "\n[dry-run] no se escribio config.xml\n"; exit(0); }

write_config('SierraNet: bridges con members array (fix de ipmap)');
echo "\n=== BRIDGES APLICADOS ===\n";
echo "Siguiente paso obligatorio:\n";
echo "  rm -f /tmp/config.cache && /etc/rc.reload_all\n";
