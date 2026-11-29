<?php
/* SierraNet — Aplica el mapa de direccionamiento definitivo a pfSense.
 *
 * PROBLEMA QUE RESUELVE
 *   Las 10 interfaces em8..em17 tenian TODAS la misma IP 10.10.10.1/24, y
 *   em18/em19 compartian 10.10.20.1/24. pfSense lo acepta sin error, pero el
 *   kernel solo responde ARP por una de ellas: los demas clientes quedan
 *   inalcanzables aunque su L2 este bien.
 *
 * SOLUCION
 *   Segmento compartido con BRIDGE: em8..em17 se unen en bridge0 con una sola
 *   IP 10.10.10.1/24 y em18/em19 en bridge1 con 10.10.20.1/24. Cada cliente
 *   conserva su IP .101-.110 del CSV y del inventario de Zabbix.
 *   Un bridge es un dominio de difusion: un solo ARP para todos los puertos.
 *
 * USO (Shell de pfSense, opcion 8, con el ISO montado):
 *   php -f /mnt/cd/ipmap.php            # aplica
 *   php -f /mnt/cd/ipmap.php --dry-run  # solo muestra lo que haria
 *
 * DESPUES
 *   rm -f /tmp/config.cache && /etc/rc.reload_all
 *   (los bridges necesitan el reload para existir en el kernel)
 */
require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

$dry = in_array('--dry-run', $argv);

global $config;
$config = parse_config(true);

/* ---------- Mapa de segmentos ---------- */
/* Cada segmento agrupa las interfaces fisicas que comparten dominio de difusion. */
$SEGMENTOS = array(
    //  clave      ip pfSense      bits  dispositivo virtual  descripcion      miembros
    'seg_res' => array('10.10.10.1', 24, 'bridge0', 'CLIENTES_RESIDENCIAL',
        array('em8','em9','em10','em11','em12','em13','em14','em15','em16','em17')),
    'seg_neg' => array('10.10.20.1', 24, 'bridge1', 'CLIENTES_NEGOCIO',
        array('em18','em19')),
);

/* ---------- 1. Crear los bridges ---------- */
$config['bridges'] = array('bridged' => array());
$bridged = array();
foreach ($SEGMENTOS as $k => $s) {
    list($ip, $bits, $dev, $descr, $miembros) = $s;
    $bridged[] = array(
        'bridgeif' => $dev,
        'members'  => implode(',', $miembros),
        'descr'    => $descr,
        'enable'   => '',
    );
    echo "bridge: $dev <- " . implode(',', $miembros) . " ($descr)\n";
}
$config['bridges']['bridged'] = $bridged;

/* ---------- 2. Reasignar interfaces logicas a los bridges ---------- */
/* Se conserva UNA interfaz logica por segmento. Las demas se retiran. */
$reasignar = array(
    'opt3' => array('if' => 'bridge0', 'ip' => '10.10.10.1', 'descr' => 'CLIENTES_RESIDENCIAL'),
    'opt13'=> array('if' => 'bridge1', 'ip' => '10.10.20.1', 'descr' => 'CLIENTES_NEGOCIO'),
);
$borrar = array('opt4','opt5','opt6','opt7','opt8','opt9','opt10','opt11','opt12','opt14');

foreach ($reasignar as $lg => $d) {
    if (!isset($config['interfaces'][$lg])) {
        // si la logica no existe, se crea
        $config['interfaces'][$lg] = array();
    }
    $config['interfaces'][$lg]['if']      = $d['if'];
    $config['interfaces'][$lg]['ipaddr']  = $d['ip'];
    $config['interfaces'][$lg]['subnet']  = 24;
    $config['interfaces'][$lg]['descr']   = $d['descr'];
    $config['interfaces'][$lg]['enable']  = '';
    unset($config['interfaces'][$lg]['gateway']);
    echo "iface $lg -> {$d['if']} {$d['ip']}/24 ({$d['descr']})\n";
}
foreach ($borrar as $lg) {
    if (isset($config['interfaces'][$lg])) {
        unset($config['interfaces'][$lg]);
        echo "iface $lg eliminada (su puerto pasa al bridge)\n";
    }
}

/* ---------- 3. DHCP: solo en el bridge, un pool por segmento ---------- */
$config['dhcpd'] = array();
$pools = array(
    'opt3'  => array('from' => '10.10.10.100', 'to' => '10.10.10.200', 'dns' => '10.10.40.10'),
    'opt13' => array('from' => '10.10.20.100', 'to' => '10.10.20.200', 'dns' => '10.10.40.10'),
    'lan'   => array('from' => '10.10.30.100', 'to' => '10.10.30.200', 'dns' => '10.10.40.10'),
    'opt1'  => array('from' => '10.10.40.100', 'to' => '10.10.40.200', 'dns' => '10.10.40.10'),
);
foreach ($pools as $lg => $p) {
    $config['dhcpd'][$lg] = array(
        'enable' => '',
        'range' => array('from' => $p['from'], 'to' => $p['to']),
        'dnsserver' => array($p['dns']),
        'numberoptions' => array(),
    );
    echo "dhcp $lg: {$p['from']}-{$p['to']}\n";
}

/* ---------- 4. Reglas: una por segmento, no por puerto ---------- */
$config['filter']['rule'] = array();
$reglas = array(
    array('opt3',  'ZABBIX_RES: ICMP+SNMP desde gestion'),
    array('opt13', 'ZABBIX_NEG: ICMP+SNMP desde gestion'),
    array('lan',   'ZABBIX_MON_LAN_ALL'),
    array('opt1',  'ZABBIX_MON_OUT'),
);
foreach ($reglas as $r) {
    $config['filter']['rule'][] = array(
        'type' => 'pass',
        'interface' => $r[0],
        'descr' => $r[1],
        'direction' => 'in',
        'ipprotocol' => 'inet',
        'statetype' => 'keep state',
        'source' => array('any' => ''),
        'destination' => array('any' => ''),
    );
    echo "regla {$r[0]}: {$r[1]}\n";
}

/* ---------- 5. Verificacion de colisiones ANTES de escribir ---------- */
echo "\nComprobando colisiones en el mapa resultante...\n";
$porIp = array();
foreach ($config['interfaces'] as $lg => $i) {
    if (!isset($i['ipaddr']) || $i['ipaddr'] == '' || $i['ipaddr'] == 'dhcp') continue;
    if (!isset($porIp[$i['ipaddr']])) $porIp[$i['ipaddr']] = array();
    $porIp[$i['ipaddr']][] = isset($i['if']) ? $i['if'] : $lg;
}
$col = 0;
foreach ($porIp as $ip => $ifs) {
    if (count($ifs) > 1) {
        echo "  COLISION $ip en: " . implode(', ', $ifs) . "\n";
        $col++;
    }
}
if ($col > 0) {
    echo "ABORTADO: $col colisiones. No se escribio nada.\n";
    exit(1);
}
echo "  0 colisiones\n";

if ($dry) {
    echo "\n[dry-run] no se escribio config.xml\n";
    exit(0);
}

write_config('SierraNet: mapa IP definitivo (bridges por segmento)');
echo "\n=== MAPA APLICADO ===\n";
echo "Siguiente paso obligatorio:\n";
echo "  rm -f /tmp/config.cache && /etc/rc.reload_all\n";
