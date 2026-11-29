<?php
/*
 * SierraNet — Arregla los bridges de pfSense 2.7.2 y deja las interfaces bien.
 *
 * BUG QUE CORRIGE
 *   pfSense 2.7.2 escribe los miembros del bridge como una CADENA:
 *       <members>em8,em9,...,em17</members>
 *   y en ese formato /etc/rc ignora el bridge sin dar error: lo crea vacio,
 *   sin ninguna interfaz unida. El puente existe con su IP pero no pasa
 *   ni un paquete, asi que los clientes no responden al ping aunque su L2
 *   este perfecto.
 *   El formato nativo que si funciona es un array de <member_interface>:
 *       <members><member_interface>em8</member_interface>...</members>
 *
 * USO (Shell de pfSense, opcion 8):
 *   php -f /mnt/cd/bridge2.php
 *   rm -f /tmp/config.cache && /etc/rc.reload_all
 */

require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

global $config;
$config = parse_config(true);

/* La seccion notifications debe ser un array: write_config() la recorre.
   Si falta, write_config() lanza TypeError y no escribe nada. */
if (!isset($config["notifications"]) || !is_array($config["notifications"])) {
    $config["notifications"] = array();
}
if (!isset($config["notifications"]["smtp"]) || !is_array($config["notifications"]["smtp"])) {
    $config["notifications"]["smtp"] = array("disable" => "");
}

$SEG = array(
    "bridge0" => array(
        "descr"   => "CLIENTES_RESIDENCIAL",
        "members" => array("em8","em9","em10","em11","em12","em13",
                           "em14","em15","em16","em17"),
        "iface"   => "opt3",
        "ip"      => "10.10.10.1",
    ),
    "bridge1" => array(
        "descr"   => "CLIENTES_NEGOCIO",
        "members" => array("em18","em19"),
        "iface"   => "opt13",
        "ip"      => "10.10.20.1",
    ),
);

/* 1. Los puertos miembro NO deben estar asignados como interfaz logica. */
foreach ($SEG as $dev => $s) {
    foreach ($s["members"] as $m) {
        foreach ($config["interfaces"] as $lg => $if) {
            if (isset($if["if"]) && $if["if"] === $m) {
                unset($config["interfaces"][$lg]);
                echo "retirada interfaz $lg (usaba $m)\n";
            }
        }
    }
}

/* 2. Bridges con members como ARRAY de member_interface (el formato nativo). */
$nuevos = array();
foreach ($SEG as $dev => $s) {
    $mem = array();
    foreach ($s["members"] as $m) {
        $mem[] = array("member_interface" => $m);
    }
    $nuevos[] = array(
        "bridgeif" => $dev,
        "members"  => $mem,
        "descr"    => $s["descr"],
        "enable"   => "",
    );
    echo "bridge $dev <- " . implode(",", $s["members"])
       . " ({$s['descr']})\n";
}
$config["bridges"] = array("bridged" => $nuevos);

/* 3. La interfaz logica del segmento apunta al bridge y lleva la IP. */
foreach ($SEG as $dev => $s) {
    $lg = $s["iface"];
    if (!isset($config["interfaces"][$lg])) {
        $config["interfaces"][$lg] = array();
    }
    $config["interfaces"][$lg]["if"]     = $dev;
    $config["interfaces"][$lg]["ipaddr"] = $s["ip"];
    $config["interfaces"][$lg]["subnet"] = 24;
    $config["interfaces"][$lg]["descr"]  = $s["descr"];
    $config["interfaces"][$lg]["enable"] = "";
    unset($config["interfaces"][$lg]["gateway"]);
    echo "iface $lg -> $dev {$s['ip']}/24\n";
}

/* 4. DHCP por segmento (una sola vez por bridge). */
$config["dhcpd"] = array();
foreach ($SEG as $dev => $s) {
    $pre = substr($s["ip"], 0, strrpos($s["ip"], "."));
    $config["dhcpd"][$s["iface"]] = array(
        "enable"        => "",
        "range"         => array("from" => "$pre.100", "to" => "$pre.200"),
        "dnsserver"     => array("10.10.40.10"),
        "numberoptions" => array(),
    );
    echo "dhcp {$s['iface']}: $pre.100-$pre.200\n";
}
$config["dhcpd"]["lan"] = array(
    "enable" => "", "range" => array("from" => "10.10.30.100", "to" => "10.10.30.200"),
    "dnsserver" => array("10.10.40.10"), "numberoptions" => array());
$config["dhcpd"]["opt1"] = array(
    "enable" => "", "range" => array("from" => "10.10.40.100", "to" => "10.10.40.200"),
    "dnsserver" => array("10.10.40.10"), "numberoptions" => array());

/* 5. Las WAN SIN separadores: un guion rompe TODAS las reglas de pf. */
$ren = array("wan" => "WAN1ISPA", "wan2" => "WAN2ISPB", "wan3" => "WAN3ISPC");
foreach ($ren as $k => $d) {
    if (isset($config["interfaces"][$k])) {
        $config["interfaces"][$k]["descr"] = $d;
        echo "wan $k -> $d\n";
    }
}

/* 6. Una regla PASS por segmento: deja pasar TODO IPv4, ICMP incluido. */
$config["filter"]["rule"] = array();
$reglas = array(
    array("opt3",  "PASS_RES: todo IPv4 (ICMP incluido)"),
    array("opt13", "PASS_NEG: todo IPv4 (ICMP incluido)"),
    array("lan",   "PASS_GESTION: todo IPv4"),
    array("opt1",  "PASS_SERVICIOS: todo IPv4"),
);
foreach ($reglas as $r) {
    $config["filter"]["rule"][] = array(
        "type" => "pass", "interface" => $r[0], "descr" => $r[1],
        "direction" => "in", "ipprotocol" => "inet", "statetype" => "keep state",
        "source" => array("any" => ""), "destination" => array("any" => ""),
    );
    echo "regla pass {$r[0]}\n";
}

/* 7. Verificar colisiones antes de escribir. */
$porIp = array();
foreach ($config["interfaces"] as $lg => $i) {
    if (!isset($i["ipaddr"]) || $i["ipaddr"] === "" || $i["ipaddr"] === "dhcp") { continue; }
    $porIp[$i["ipaddr"]][] = isset($i["if"]) ? $i["if"] : $lg;
}
$col = 0;
foreach ($porIp as $ip => $ifs) {
    if (count($ifs) > 1) {
        echo "COLISION $ip en: " . implode(",", $ifs) . "\n";
        $col++;
    }
}
echo "colisiones: $col\n";
if ($col > 0) {
    echo "ABORTADO: no se escribio nada.\n";
    exit(1);
}

write_config("SierraNet: bridges member_interface + WAN sin separadores");
echo "=== ESCRITO OK ===\n";
echo "siguiente: rm -f /tmp/config.cache && /etc/rc.reload_all\n";
