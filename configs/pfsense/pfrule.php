<?php
/* SierraNet — Abre el firewall de pfSense para el NMS Zabbix (VLAN 30).
   Uso: php -f /mnt/cd/pfrule.php  y después /etc/rc.filter_configure_sync */
require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

global $config;
$config = parse_config(true);

if (!is_array($config["filter"])) { $config["filter"] = array(); }
if (!is_array($config["filter"]["rule"])) { $config["filter"]["rule"] = array(); }

$n = 0;
$descr = "ZABBIX_MON_LAN_ALL";
$exists = false;
foreach ($config["filter"]["rule"] as $r) {
    if (($r["descr"] ?? "") === $descr) { $exists = true; }
}
if (!$exists) {
    $config["filter"]["rule"][] = array(
        "type" => "pass",
        "interface" => "lan",
        "descr" => $descr,
        "direction" => "in",
        "ipprotocol" => "inet",
        "statetype" => "keep state",
        "source" => array("any" => ""),
        "destination" => array("any" => ""),
    );
    $n++;
}
/* Regla de salida hacia la VLAN de servicios y WANs (ICMP/SNMP) */
$descr2 = "ZABBIX_MON_OUT";
$exists2 = false;
foreach ($config["filter"]["rule"] as $r) {
    if (($r["descr"] ?? "") === $descr2) { $exists2 = true; }
}
if (!$exists2) {
    foreach (array("opt1", "wan", "wan2", "wan3") as $ifc) {
        $config["filter"]["rule"][] = array(
            "type" => "pass", "interface" => $ifc, "descr" => $descr2,
            "direction" => "in", "ipprotocol" => "inet",
            "statetype" => "keep state",
            "source" => array("any" => ""), "destination" => array("any" => ""),
        );
        $n++;
    }
}

write_config("SierraNet: reglas Zabbix LAN_ALL/OUT");
echo "ADDED={$n} TOTAL=" . count($config["filter"]["rule"]) . "\n";
