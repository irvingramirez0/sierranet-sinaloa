<?php
/*
 * SierraNet — Bridges de pfSense 2.7.2, en el formato que el codigo acepta.
 *
 * POR QUE FALLABAN LOS BRIDGES
 *   En /etc/inc/interfaces.inc (interface_bridge_configure) pfSense hace:
 *       $members = explode(',', $bridge['members']);
 *       $checklist = get_configured_interface_list();
 *       foreach ($members as $member) {
 *           if (empty($checklist[$member])) { continue; }   <-- se salta
 *           $realif = get_real_interface($member);          <-- logico -> emN
 *       }
 *   Es decir: <members> guarda NOMBRES LOGICOS (opt4, opt5...), no "em8".
 *   get_configured_interface_list() devuelve las claves de $config['interfaces']
 *   (wan, lan, opt3...). Si el miembro es "em8", nunca esta en esa lista y
 *   pfSense crea el bridge VACIO sin avisar. Ese era el fallo: el bridge existia
 *   con su IP pero sin ningun puerto unido, asi que los clientes no respondian.
 *
 * LO QUE HACE ESTE SCRIPT
 *   1. Asigna cada puerto em8..em17 a una interfaz logica SIN IP (opt4..opt12
 *      mas las que hagan falta). Sin IP porque el bridge es quien la lleva.
 *   2. Escribe <members> con esas claves logicas separadas por comas.
 *   3. Asigna bridge0 a una interfaz logica con 10.10.10.1/24.
 *
 * USO
 *   php -f /mnt/cd/bridge3.php
 *   rm -f /tmp/config.cache && /etc/rc.reload_all
 */

require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

global $config;
$config = parse_config(true);

$SEGMENTOS = array(
    "bridge0" => array(
        "descr"   => "CLIENTES_RESIDENCIAL",
        "puertos" => array("em8","em9","em10","em11","em12",
                           "em13","em14","em15","em16","em17"),
        "ip"      => "10.10.10.1",
    ),
    "bridge1" => array(
        "descr"   => "CLIENTES_NEGOCIO",
        "puertos" => array("em18","em19"),
        "ip"      => "10.10.20.1",
    ),
);

/* Claves optN libres: las que no existan ya en $config['interfaces']. */
function clave_libre(&$config) {
    for ($i = 2; $i <= 30; $i++) {
        $k = "opt" . $i;
        if (!isset($config["interfaces"][$k])) { return $k; }
    }
    return null;
}

/* Quitar cualquier interfaz logica que apunte a un puerto o a un bridge
   que vamos a reconfigurar, para no dejar restos con IP. */
$puertos_todos = array();
foreach ($SEGMENTOS as $s) { foreach ($s["puertos"] as $p) { $puertos_todos[$p] = 1; } }
foreach ($config["interfaces"] as $lg => $if) {
    if (!isset($if["if"])) { continue; }
    if (isset($puertos_todos[$if["if"]]) || $if["if"] === "bridge0" || $if["if"] === "bridge1") {
        unset($config["interfaces"][$lg]);
        echo "quitada $lg (usaba {$if['if']})\n";
    }
}

$bridges = array();
foreach ($SEGMENTOS as $dev => $s) {
    $logicas = array();

    foreach ($s["puertos"] as $p) {
        $k = clave_libre($config);
        if ($k === null) { echo "ERROR sin clave para $p\n"; exit(1); }
        $config["interfaces"][$k] = array(
            "if"     => $p,
            "descr"  => strtoupper($p) . " PUERTO BRIDGE",
            "enable" => "",
        );
        $logicas[] = $k;
        echo "puerto $p -> $k (sin IP)\n";
    }

    $bridges[] = array(
        "bridgeif" => $dev,
        "members"  => implode(",", $logicas),
        "descr"    => $s["descr"],
        "enable"   => "",
    );
    echo "bridge $dev members=" . implode(",", $logicas) . "\n";

    /* Interfaz logica del bridge, con la IP del segmento. */
    $kb = clave_libre($config);
    if ($kb === null) { echo "ERROR sin clave para $dev\n"; exit(1); }
    $config["interfaces"][$kb] = array(
        "if"     => $dev,
        "ipaddr" => $s["ip"],
        "subnet" => 24,
        "descr"  => $s["descr"],
        "enable" => "",
    );
    echo "iface $kb -> $dev {$s['ip']}/24\n";
    $SEGMENTOS[$dev]["logica"] = $kb;
}

$config["bridges"] = array("bridged" => $bridges);

/* DHCP en la interfaz logica de cada bridge. */
if (!isset($config["dhcpd"]) || !is_array($config["dhcpd"])) { $config["dhcpd"] = array(); }
foreach ($SEGMENTOS as $dev => $s) {
    $pre = substr($s["ip"], 0, strrpos($s["ip"], "."));
    $kb = $s["logica"];
    $config["dhcpd"][$kb] = array(
        "enable"        => "",
        "range"         => array("from" => "$pre.100", "to" => "$pre.200"),
        "dnsserver"     => array("10.10.40.10"),
        "numberoptions" => array(),
    );
    echo "dhcp $kb: $pre.100-$pre.200\n";
}

/* Las WAN sin separadores: un guion rompe TODAS las reglas de pf. */
foreach (array("wan" => "WAN1ISPA", "wan2" => "WAN2ISPB", "wan3" => "WAN3ISPC") as $k => $d) {
    if (isset($config["interfaces"][$k])) {
        $config["interfaces"][$k]["descr"] = $d;
    }
}

/* Una regla PASS por segmento: pasa TODO IPv4, ICMP incluido. */
$reglas = array();
foreach ($SEGMENTOS as $dev => $s) {
    $reglas[] = array($s["logica"], "PASS {$s['descr']}: todo IPv4 (ICMP incluido)");
}
$existentes = array();
if (isset($config["filter"]["rule"]) && is_array($config["filter"]["rule"])) {
    foreach ($config["filter"]["rule"] as $r) {
        if (!in_array($r["interface"], array("bridge0","bridge1"), true)) { $existentes[] = $r; }
    }
}
foreach ($existentes as $r) { $reglas[] = array($r["interface"], $r["descr"]); }

$config["filter"]["rule"] = array();
foreach ($reglas as $r) {
    $config["filter"]["rule"][] = array(
        "type" => "pass", "interface" => $r[0], "descr" => $r[1],
        "direction" => "in", "ipprotocol" => "inet", "statetype" => "keep state",
        "source" => array("any" => ""), "destination" => array("any" => ""),
    );
    echo "regla pass {$r[0]}\n";
}

$config["notifications"] = array("smtp" => array("disable" => ""));

write_config("SierraNet: bridges con members logicos (arreglo definitivo)");
echo "=== ESCRITO OK ===\n";
echo "siguiente: rm -f /tmp/config.cache && /etc/rc.reload_all\n";
