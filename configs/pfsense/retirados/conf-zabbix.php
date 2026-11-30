<?php
/*
 * SierraNet — Habilita el monitoreo Zabbix desde la VLAN de gestión (10.10.30.0/24).
 *
 * Añade las reglas que faltan para que el NMS (10.10.30.10) pueda:
 *   - ICMP echo (monitoreo de disponibilidad por ping / plantilla ICMP simple)
 *   - SNMP v2c UDP/161 en localhost de pfSense (poll de interfaces)
 *   - Zabbix agent TCP/10050 (monitoreo por agente)
 *   - DNS TCP/UDP 53 y HTTP/HTTPS 80/443 para disponibilidad de servicios
 *   - SSH TCP/22 (ya existía; se conserva)
 *
 * Uso (desde la shell de pfSense con el ISO montado en /mnt/cd):
 *   php -f /mnt/cd/conf-zabbix.php
 *   php -f /mnt/cd/apply.php
 */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');

global $config;
$log = [];

/* ---------- 1. SNMP: permitir la VLAN de gestión ---------- */
$config['snmpd'] = [
    'rocommunity' => 'sierra2026',
    'syslocation' => 'SierraNet - Culiacan',
    'syscontact'  => 'noc@sierranet.mx',
    'enable'      => '',
    'networks'    => '10.10.30.0/24',
];
$log[] = 'SNMP v2c habilitado: comunidad sierra2026 desde 10.10.30.0/24';

/* ---------- 2. Reglas de firewall para la VLAN de gestión ---------- */
if (!is_array($config['filter'])) { $config['filter'] = []; }
if (!is_array($config['filter']['rule'])) { $config['filter']['rule'] = []; }

function zbx_rule($iface, $descr, $proto, $port = null) {
    $r = [
        'type'        => 'pass',
        'interface'   => $iface,
        'descr'       => $descr,
        'direction'   => 'in',
        'ipprotocol'  => 'inet',
        'statetype'   => 'keep state',
        'source'      => ['any' => ''],
        'destination' => ['any' => ''],
    ];
    if ($proto) {
        $r['protocol'] = $proto;
    }
    if ($port) {
        $r['destination']['port'] = $port;
    }
    return $r;
}

/* Evitar duplicados: elimina reglas previas con la misma descripción */
$nuevas = [
    zbx_rule('lan',  'ZABBIX_MON_ICMP',      'icmp'),
    zbx_rule('lan',  'ZABBIX_MON_SNMP',      'udp',  '161'),
    zbx_rule('lan',  'ZABBIX_MON_AGENTE',    'tcp',  '10050'),
    zbx_rule('lan',  'ZABBIX_MON_HTTPS',     'tcp',  '443'),
    zbx_rule('lan',  'ZABBIX_MON_HTTP',      'tcp',  '80'),
    zbx_rule('lan',  'ZABBIX_MON_SSH',       'tcp',  '22'),
    zbx_rule('lan',  'ZABBIX_MON_DNS_TCP',   'tcp',  '53'),
    zbx_rule('lan',  'ZABBIX_MON_DNS_UDP',   'udp',  '53'),
];
$descr_nuevas = array_column($nuevas, 'descr');
$conservadas = [];
foreach ($config['filter']['rule'] as $r) {
    if (!in_array($r['descr'] ?? '', $descr_nuevas, true)) {
        $conservadas[] = $r;
    }
}
$config['filter']['rule'] = array_merge($conservadas, $nuevas);
$log[] = sprintf('Reglas de monitoreo: %d añadidas (%d reglas totales)',
                 count($nuevas), count($config['filter']['rule']));

/* ---------- 3. Permitir que el NMS alcance la VLAN de servicios ---------- */
$this_if = 'opt1';
$descr_serv = 'ZABBIX_MON_SERVICIOS';
$existe = false;
foreach ($config['filter']['rule'] as $r) {
    if (($r['descr'] ?? '') === $descr_serv) { $existe = true; }
}
if (!$existe) {
    $config['filter']['rule'][] = zbx_rule($this_if, $descr_serv, null);
    $log[] = 'Regla de salida de SERVICIOS añadida';
}

/* ---------- 4. Guardar ---------- */
write_config('SierraNet: reglas de monitoreo Zabbix en VLAN de gestión');
$log[] = 'config.xml guardado';

echo "=== CONFIG ZABBIX APLICADA ===\n";
foreach ($log as $l) { echo "  OK  {$l}\n"; }
echo "=== Recargar filtro: php -f /mnt/cd/apply.php ===\n";
