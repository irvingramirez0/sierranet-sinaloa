<?php
/*
 * SierraNet — Configuración completa de pfSense por API interna.
 * Uso (desde la shell de pfSense, con el ISO montado en /mnt):
 *   php -f /mnt/conf.php
 */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');

$log = [];

/* ---------- 1. VLANs sobre em1 (troncal hacia SW-CORE) ---------- */
global $config;
$vlans = [
    10 => 'RESIDENCIAL', 20 => 'NEGOCIOS', 30 => 'GESTION',
    40 => 'SERVICIOS',   50 => 'EXPANSION',
];
if (!is_array($config['vlans'])) { $config['vlans'] = []; }
if (!is_array($config['vlans']['vlan'])) { $config['vlans']['vlan'] = []; }
foreach ($vlans as $tag => $descr) {
    $exists = false;
    foreach ($config['vlans']['vlan'] as $v) {
        if ($v['tag'] == $tag && $v['if'] == 'em1') { $exists = true; }
    }
    if (!$exists) {
        $config['vlans']['vlan'][] = [
            'if'    => 'em1',
            'tag'   => $tag,
            'pcpu'  => '',
            'descr' => $descr,
            'vlanif' => "em1.{$tag}",
        ];
        $log[] = "VLAN {$tag} creada";
    }
}

/* ---------- 2. Interfaces con IP ---------- */
$ifaces = [
    'opt3' => ['if' => 'em1.10', 'ip' => '10.10.10.1', 'subnet' => 24, 'descr' => 'LAN10-RESIDENCIAL',  'dhcp' => true],
    'opt4' => ['if' => 'em1.20', 'ip' => '10.10.20.1', 'subnet' => 24, 'descr' => 'LAN20-NEGOCIOS',     'dhcp' => true],
    'lan'  => ['if' => 'em1.30', 'ip' => '10.10.30.1', 'subnet' => 24, 'descr' => 'LAN30-GESTION',      'dhcp' => true],
    'opt1' => ['if' => 'em1.40', 'ip' => '10.10.40.1', 'subnet' => 24, 'descr' => 'LAN40-SERVICIOS',    'dhcp' => true],
    'opt2' => ['if' => 'em1.50', 'ip' => '10.10.50.1', 'subnet' => 24, 'descr' => 'LAN50-EXPANSION',    'dhcp' => true],
];
foreach ($ifaces as $key => $d) {
    if (!is_array($config['interfaces'][$key] ?? null)) { $config['interfaces'][$key] = []; }
    $config['interfaces'][$key]['if']      = $d['if'];
    $config['interfaces'][$key]['descr']   = $d['descr'];
    $config['interfaces'][$key]['ipaddr']  = $d['ip'];
    $config['interfaces'][$key]['subnet']  = $d['subnet'];
    $config['interfaces'][$key]['enable']  = '';
    unset($config['interfaces'][$key]['dhcp']);
    $log[] = "Interfaz {$key} = {$d['if']} {$d['ip']}/{$d['subnet']}";
}

/* ---------- 3. WANs (ISP-A/B/C) y gateways ---------- */
$wans = [
    'wan'  => ['if' => 'em2', 'ip' => '100.64.10.2', 'gw' => '100.64.10.1', 'descr' => 'WAN1-ISP-A'],
    'opt5' => ['if' => 'em3', 'ip' => '100.64.20.2', 'gw' => '100.64.20.1', 'descr' => 'WAN2-ISP-B'],
    'opt6' => ['if' => 'em4', 'ip' => '100.64.30.2', 'gw' => '100.64.30.1', 'descr' => 'WAN3-ISP-C'],
];
foreach ($wans as $key => $d) {
    $config['interfaces'][$key] = [
        'if' => $d['if'], 'descr' => $d['descr'], 'enable' => '',
        'ipaddr' => $d['ip'], 'subnet' => 30, 'gateway' => 'GW_' . strtoupper($key),
    ];
}
if (!is_array($config['gateways'])) { $config['gateways'] = []; }
if (!is_array($config['gateways']['gateway_item'])) { $config['gateways']['gateway_item'] = []; }
$config['gateways']['gateway_item'] = [];
foreach ($wans as $key => $d) {
    $config['gateways']['gateway_item'][] = [
        'interface' => $key, 'gateway' => $d['gw'], 'name' => 'GW_' . strtoupper($key),
        'weight' => 1, 'ipprotocol' => 'inet', 'descr' => $d['descr'],
    ];
    $log[] = "Gateway GW_" . strtoupper($key) . " = {$d['gw']}";
}

/* ---------- 4. Grupos de gateways (balanceo y failover) ---------- */
if (!is_array($config['gateway_groups'])) { $config['gateway_groups'] = []; }
if (!is_array($config['gateway_groups']['gateway_group'])) { $config['gateway_groups']['gateway_group'] = []; }
$config['gateway_groups']['gateway_group'] = [];
$config['gateway_groups']['gateway_group'][] = [
    'name' => 'LOADBALANCE', 'trigger' => 'down', 'descr' => 'Balanceo ISP-A + ISP-B',
    'item' => [
        ['gateway' => 'GW_WAN|GW_WAN',  'tier' => 1, 'weight' => 1],
        ['gateway' => 'GW_OPT5|GW_OPT5', 'tier' => 1, 'weight' => 1],
    ],
];
$config['gateway_groups']['gateway_group'][] = [
    'name' => 'FAILOVER', 'trigger' => 'downloss', 'descr' => 'Failover a ISP-C',
    'item' => [
        ['gateway' => 'GW_WAN|GW_WAN',   'tier' => 1, 'weight' => 1],
        ['gateway' => 'GW_OPT5|GW_OPT5', 'tier' => 1, 'weight' => 1],
        ['gateway' => 'GW_OPT6|GW_OPT6', 'tier' => 2, 'weight' => 1],
    ],
];
$log[] = "Grupos de gateways: LOADBALANCE y FAILOVER";

/* ---------- 5. DHCP por VLAN con reservas ---------- */
$reservas = [
    'lan10' => [
        ['mac' => '02:00:00:00:10:01', 'ip' => '10.10.10.101', 'hostname' => 'C-R01-casa-ruiz',        'descr' => 'Casa Ruiz'],
        ['mac' => '02:00:00:00:10:02', 'ip' => '10.10.10.102', 'hostname' => 'C-R02-abarrotes-sierra','descr' => 'Abarrotes La Sierra'],
        ['mac' => '02:00:00:00:10:03', 'ip' => '10.10.10.103', 'hostname' => 'C-R03-valenzuela',      'descr' => 'Familia Valenzuela'],
        ['mac' => '02:00:00:00:10:04', 'ip' => '10.10.10.104', 'hostname' => 'C-R04-don-chuy',        'descr' => 'Tienda Don Chuy'],
        ['mac' => '02:00:00:00:10:05', 'ip' => '10.10.10.105', 'hostname' => 'C-R05-clinica',         'descr' => 'Clinica San Miguel'],
        ['mac' => '02:00:00:00:10:06', 'ip' => '10.10.10.106', 'hostname' => 'C-R06-escuela',         'descr' => 'Escuela Comunidad'],
        ['mac' => '02:00:00:00:10:07', 'ip' => '10.10.10.107', 'hostname' => 'C-R07-lopez',           'descr' => 'Hogar Lopez'],
        ['mac' => '02:00:00:00:10:08', 'ip' => '10.10.10.108', 'hostname' => 'C-R08-medina',          'descr' => 'Hogar Medina'],
        ['mac' => '02:00:00:00:10:09', 'ip' => '10.10.10.109', 'hostname' => 'C-R09-rancho',          'descr' => 'Rancho El Encino'],
        ['mac' => '02:00:00:00:10:10', 'ip' => '10.10.10.110', 'hostname' => 'C-R10-castro',          'descr' => 'Hogar Castro'],
    ],
    'lan20' => [
        ['mac' => '02:00:00:00:20:01', 'ip' => '10.10.20.101', 'hostname' => 'C-N01-ferreteria',      'descr' => 'Ferreteria Montenegro'],
        ['mac' => '02:00:00:00:20:02', 'ip' => '10.10.20.102', 'hostname' => 'C-N02-cafe',            'descr' => 'Cafe de la Plaza'],
    ],
];
if (!is_array($config['dhcpd'])) { $config['dhcpd'] = []; }
foreach ($ifaces as $key => $d) {
    $rango = [
        'opt3' => ['10.10.10.100', '10.10.10.200'],
        'opt4' => ['10.10.20.100', '10.10.20.200'],
        'lan'  => ['10.10.30.100', '10.10.30.200'],
        'opt1' => ['10.10.40.100', '10.10.40.200'],
        'opt2' => ['10.10.50.100', '10.10.50.200'],
    ];
    if (!isset($rango[$key])) { continue; }
    $config['dhcpd'][$key] = [
        'enable' => '', 'range' => ['from' => $rango[$key][0], 'to' => $rango[$key][1]],
        'ddnsdomain' => '', 'dnsserver' => ['10.10.40.10'], 'numberoptions' => [],
    ];
}
foreach ($reservas as $iface => $lista) {
    $config['dhcpd'][$iface]['staticmap'] = [];
    foreach ($lista as $r) {
        $config['dhcpd'][$iface]['staticmap'][] = [
            'mac' => $r['mac'], 'ipaddr' => $r['ip'],
            'hostname' => $r['hostname'], 'descr' => $r['descr'],
        ];
    }
    $log[] = "DHCP {$iface}: " . count($lista) . " reservas";
}

/* ---------- 6. SNMP ---------- */
$config['snmpd'] = [
    'rocommunity' => 'sierra2026', 'syslocation' => 'SierraNet - Culiacan',
    'syscontact' => 'noc@sierranet.mx', 'enable' => '',
    'networks' => '10.10.30.0/24',
];

/* ---------- 7. Reglas de firewall ---------- */
function sierra_rule($iface, $descr, $dst_port = null, $action = 'pass', $dst = 'any') {
    $r = [
        'type' => $action, 'interface' => $iface, 'descr' => $descr,
        'direction' => 'in', 'ipprotocol' => 'inet', 'statetype' => 'keep state',
        'destination' => ['network' => $dst],
    ];
    if ($dst_port) { $r['destination']['port'] = $dst_port; $r['protocol'] = 'tcp'; }
    return $r;
}
$config['filter'] = ['rule' => []];
foreach (['opt3', 'opt4', 'opt1', 'opt2'] as $i) {
    $config['filter']['rule'][] = sierra_rule($i, "Permitir salida {$i}", null, 'pass', 'any');
}
// SSH solo desde VLAN 30 (gestión)
$config['filter']['rule'][] = sierra_rule('opt3', 'BLOQUEO SSH desde residencial', '22', 'block');
$config['filter']['rule'][] = sierra_rule('opt4', 'BLOQUEO SSH desde negocios', '22', 'block');
$config['filter']['rule'][] = sierra_rule('lan',  'SSH permitido desde gestión', '22', 'pass');
$log[] = "Reglas de firewall creadas";

/* ---------- 8. Guardar ---------- */
write_config('SierraNet: VLANs, DHCP, gateways, SNMP y reglas');
$log[] = 'config.xml guardado';

echo "=== SIERRANET CONFIG ===\n";
foreach ($log as $l) { echo "  OK  {$l}\n"; }
echo "=== RECARGAR: /etc/rc.reload_all o reiniciar ===\n";
