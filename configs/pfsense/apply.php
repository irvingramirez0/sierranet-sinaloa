<?php
/* SierraNet — aplica la configuración guardada al kernel (VLANs, IPs, servicios). */
require_once('globals.inc');
require_once('config.inc');
require_once('functions.inc');
require_once('util.inc');
require_once('interfaces.inc');
require_once('filter.inc');
require_once('services.inc');
require_once('openvpn.inc');

echo "=== Aplicando VLANs ===\n";
if (function_exists('interfaces_vlan_configure')) {
    interfaces_vlan_configure();
    echo "  VLANs configuradas\n";
}
foreach (config_get_path('vlans/vlan', []) as $vlan) {
    $realif = $vlan['vlanif'];
    echo "  {realif}\n";
}

echo "=== Asignando interfaces ===\n";
interfaces_configure();
echo "  OK\n";

echo "=== Servicios ===\n";
if (function_exists('services_dhcpd_configure')) { services_dhcpd_configure(); echo "  DHCP\n"; }
if (function_exists('snmpd_configure')) { snmpd_configure(); echo "  SNMP\n"; }
if (function_exists('filter_configure')) { filter_configure(); echo "  Firewall\n"; }

echo "=== Interfaces activas ===\n";
foreach (config_get_path('interfaces', []) as $key => $iface) {
    if (!empty($iface['if'])) { echo "  {$key} -> {$iface['if']}\n"; }
}
echo "=== LISTO ===\n";
