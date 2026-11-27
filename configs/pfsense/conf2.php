<?php
/*
 * SierraNet v2 — Configuración con interfaces DIRECTAS (sin switch).
 * Mapa: em2=WAN1(ISP-A) em3=WAN2(ISP-B) em4=WAN3(ISP-C)
 *       em5=MGMT(lab)  em6=SERVICIOS  em7=GESTION
 *       em8..em17 = C-R01..C-R10 (residencial)  em18..em19 = C-N01..C-N02
 */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');

global $config;
$log = [];

/* ---------- Interfaces de acceso directo ---------- */
$interfaces = [
    // key    iface  ip             bits descr               segmento
    'opt3' => ['em8',  '10.10.10.1', 24, 'C_R01_CASA_RUIZ'],
    'opt4' => ['em9',  '10.10.10.1', 24, 'C_R02_ABARROTES'],
    'opt5' => ['em10', '10.10.10.1', 24, 'C_R03_VALENZUELA'],
    'opt6' => ['em11', '10.10.10.1', 24, 'C_R04_DON_CHUY'],
    'opt7' => ['em12', '10.10.10.1', 24, 'C_R05_CLINICA'],
    'opt8' => ['em13', '10.10.10.1', 24, 'C_R06_ESCUELA'],
    'opt9' => ['em14', '10.10.10.1', 24, 'C_R07_LOPEZ'],
    'opt10'=> ['em15', '10.10.10.1', 24, 'C_R08_MEDINA'],
    'opt11'=> ['em16', '10.10.10.1', 24, 'C_R09_RANCHO'],
    'opt12'=> ['em17', '10.10.10.1', 24, 'C_R10_CASTRO'],
    'opt13'=> ['em18', '10.10.20.1', 24, 'C_N01_FERRETERIA'],
    'opt14'=> ['em19', '10.10.20.1', 24, 'C_N02_CAFE'],
];

/* VLANs ya no necesarias: se limpian */
$config['vlans'] = ['vlan' => []];

$config['interfaces'] = [];
/* WANs */
$wan_defs = [
    'wan'  => ['em2', '100.64.10.2', 30, 'WAN1-ISP-A', '100.64.10.1', 'GW_WAN'],
    'wan2' => ['em3', '100.64.20.2', 30, 'WAN2-ISP-B', '100.64.20.1', 'GW_WAN2'],
    'wan3' => ['em4', '100.64.30.2', 30, 'WAN3-ISP-C', '100.64.30.1', 'GW_WAN3'],
];
foreach ($wan_defs as $k => [$if, $ip, $bits, $descr, $gw, $gwname]) {
    $config['interfaces'][$k] = [
        'if' => $if, 'descr' => $descr, 'enable' => '',
        'ipaddr' => $ip, 'subnet' => $bits, 'gateway' => $gwname,
    ];
}
/* LAN de gestión (em7) */
$config['interfaces']['lan'] = [
    'if' => 'em7', 'descr' => 'LAN_GESTION', 'enable' => '',
    'ipaddr' => '10.10.30.1', 'subnet' => 24,
];
/* Servicios (em6) */
$config['interfaces']['opt1'] = [
    'if' => 'em6', 'descr' => 'SERVICIOS', 'enable' => '',
    'ipaddr' => '10.10.40.1', 'subnet' => 24,
];
/* Clientes directos */
foreach ($interfaces as $key => [$if, $ip, $bits, $descr]) {
    if (isset($config['interfaces'][$key])) { continue; }
    $config['interfaces'][$key] = [
        'if' => $if, 'descr' => $descr, 'enable' => '',
        'ipaddr' => $ip, 'subnet' => $bits,
    ];
}
$log[] = 'Interfaces: 3 WAN + gestión + servicios + 12 clientes directos';

/* ---------- Gateways y grupos ---------- */
$config['gateways'] = ['gateway_item' => []];
foreach (['wan' => ['GW_WAN', '100.64.10.1'], 'wan2' => ['GW_WAN2', '100.64.20.1'],
          'wan3' => ['GW_WAN3', '100.64.30.1']] as $if => [$name, $gw]) {
    $config['gateways']['gateway_item'][] = [
        'interface' => $if, 'gateway' => $gw, 'name' => $name,
        'weight' => 1, 'ipprotocol' => 'inet',
    ];
}
$config['gateway_groups'] = ['gateway_group' => [
    ['name' => 'LOADBALANCE', 'trigger' => 'down', 'descr' => 'Balanceo ISP-A + ISP-B',
     'item' => [['gateway' => 'GW_WAN|GW_WAN', 'tier' => 1, 'weight' => 1],
                ['gateway' => 'GW_WAN2|GW_WAN2', 'tier' => 1, 'weight' => 1]]],
    ['name' => 'FAILOVER', 'trigger' => 'downloss', 'descr' => 'Failover a ISP-C',
     'item' => [['gateway' => 'GW_WAN|GW_WAN', 'tier' => 1, 'weight' => 1],
                ['gateway' => 'GW_WAN2|GW_WAN2', 'tier' => 1, 'weight' => 1],
                ['gateway' => 'GW_WAN3|GW_WAN3', 'tier' => 2, 'weight' => 1]]],
]];
$log[] = 'Gateways + LOADBALANCE + FAILOVER';

/* ---------- DHCP en todas las interfaces de clientes ---------- */
$config['dhcpd'] = [];
$dhcp_ifaces = ['opt3'=>'10.10.10', 'opt4'=>'10.10.10', 'opt5'=>'10.10.10', 'opt6'=>'10.10.10',
                'opt7'=>'10.10.10', 'opt8'=>'10.10.10', 'opt9'=>'10.10.10', 'opt10'=>'10.10.10',
                'opt11'=>'10.10.10', 'opt12'=>'10.10.10', 'opt13'=>'10.10.20', 'opt14'=>'10.10.20',
                'lan'=>'10.10.30', 'opt1'=>'10.10.40'];
foreach ($dhcp_ifaces as $if => $prefix) {
    $config['dhcpd'][$if] = [
        'enable' => '', 'range' => ['from' => "{$prefix}.100", 'to' => "{$prefix}.200"],
        'dnsserver' => ['10.10.40.10'], 'numberoptions' => [],
    ];
}
$log[] = 'DHCP en 14 interfaces';

/* ---------- SNMP ---------- */
$config['snmpd'] = [
    'rocommunity' => 'sierra2026', 'syslocation' => 'SierraNet - Culiacan',
    'syscontact' => 'noc@sierranet.mx', 'enable' => '', 'networks' => '10.10.30.0/24',
];

/* ---------- Reglas ---------- */
function sierra_rule($iface, $descr, $port = null, $type = 'pass') {
    // pfSense exige 'source' explicitamente; sin él la regla se descarta
    $r = [
        'type' => $type,
        'interface' => $iface,
        'descr' => $descr,
        'direction' => 'in',
        'ipprotocol' => 'inet',
        'statetype' => 'keep state',
        'source' => ['any' => ''],
        'destination' => ['any' => ''],
    ];
    if ($port) { $r['destination']['port'] = $port; $r['protocol'] = 'tcp'; }
    return $r;
}
$config['filter'] = ['rule' => []];
$client_ifaces = array_keys($interfaces);
foreach ($client_ifaces as $i) {
    $config['filter']['rule'][] = sierra_rule($i, "Salida {$i}");
    $config['filter']['rule'][] = sierra_rule($i, "Bloqueo SSH {$i}", '22', 'block');
}
$config['filter']['rule'][] = sierra_rule('lan', 'SSH desde gestión', '22', 'pass');
$config['filter']['rule'][] = sierra_rule('opt1', 'Servicios libre');
$log[] = 'Reglas de firewall (SSH bloqueado en clientes)';

write_config('SierraNet v2: interfaces directas sin switch');
echo "=== CONFIG v2 APLICADA ===\n";
foreach ($log as $l) { echo "  OK  {$l}\n"; }
