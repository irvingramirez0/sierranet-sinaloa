<?php
/*
 * SierraNet v2 — Configuracion completa de pfSense CE 2.7.2 en un solo paso.
 *
 * QUE HACE
 *   1. Crea las VLAN 10 (residencial), 20 (negocios) y 40 (servicios) sobre el
 *      tronco em8, con sus interfaces logicas y direccionamiento.
 *   2. Asigna los 3 WAN y la LAN de gestion.
 *   3. Configura DHCP en las 3 VLAN con las 12 reservas estaticas.
 *   4. Crea los grupos de gateway LOADBALANCE (A+B) y FAILOVER (C).
 *   5. Crea los 4 limitadores dummynet por plan.
 *   6. Crea las reglas de firewall por zona + el bloqueo de SSH desde LAN.
 *   7. Habilita SNMP con la comunidad sierra2026.
 *
 * NOMENCLATURA — REGLA CRITICA
 *   Ningun descr lleva guion, guion bajo ni punto. pfctl lee "$WAN1-ISP-A" como
 *   la variable $WAN1 seguida de "-ISP-A", falla la macro y aborta la carga de
 *   TODAS las reglas. Sintoma: pfctl -sr | wc -l devuelve 0 y no hay forwarding.
 *
 * ES IDEMPOTENTE
 *   Se puede ejecutar varias veces. Borra lo que el mismo creo antes de crearlo
 *   de nuevo, pero NO toca reglas que no lleven su marca de origen.
 *
 * NO BORRA REGLAS AJENAS
 *   A diferencia de ipmap.php y bridgefix.php (retirados), que hacian
 *   $config['filter']['rule'] = array(), este script solo elimina las entradas
 *   cuyo 'descr' empieza por SIERRANET_.
 *
 * USO (consola de pfSense, opcion 8 - Shell):
 *   php -f /mnt/cd/pfsense-v2.php
 *   rm -f /tmp/config.cache
 *   /etc/rc.reload_all
 *
 * VERIFICACION (en la misma shell):
 *   pfctl -sr | wc -l          # > 100
 *   dnctl pipe show            # 4 pipes
 *   ifconfig | grep vlan       # 3 VLANs
 *   grep -c staticmap /cf/conf/config.xml   # 12
 */

require_once("/etc/inc/globals.inc");
require_once("/etc/inc/config.inc");
require_once("/etc/inc/util.inc");

global $config;
$config = parse_config(true);

$MARCA = "SIERRANET_";

/* ------------------------------------------------------------------ *
 * 0. INVENTARIO DE ENTRADA
 * ------------------------------------------------------------------ */

$WANS = array(
    "wan"  => array("if" => "em2", "descr" => "WAN1ISPA", "ip" => "100.64.10.2", "gw" => "100.64.10.1", "name" => "GW_ISPA"),
    "wan2" => array("if" => "em3", "descr" => "WAN2ISPB", "ip" => "100.64.20.2", "gw" => "100.64.20.1", "name" => "GW_ISPB"),
    "wan3" => array("if" => "em4", "descr" => "WAN3ISPC", "ip" => "100.64.30.2", "gw" => "100.64.30.1", "name" => "GW_ISPC"),
);

$GESTION = array("if" => "em7", "descr" => "GESTION", "ip" => "10.10.30.1");

$VLANS = array(
    "vlan10" => array("tag" => 10, "descr" => "VLAN10RES", "ip" => "10.10.10.1", "pools" => array("10.10.10.100", "10.10.10.150")),
    "vlan20" => array("tag" => 20, "descr" => "VLAN20NEG", "ip" => "10.10.20.1", "pools" => array("10.10.20.100", "10.10.20.120")),
    "vlan40" => array("tag" => 40, "descr" => "VLAN40SRV", "ip" => "10.10.40.1", "pools" => array("10.10.40.100", "10.10.40.150")),
);

$TRONCO = "em8";

/* 12 reservas: MAC -> IP. Las MAC coinciden con configs/clientes/reservas.csv */
$RESERVAS = array(
    "02:00:00:00:10:01" => array("C-R01", "10.10.10.101", "vlan10"),
    "02:00:00:00:10:02" => array("C-R02", "10.10.10.102", "vlan10"),
    "02:00:00:00:10:03" => array("C-R03", "10.10.10.103", "vlan10"),
    "02:00:00:00:10:04" => array("C-R04", "10.10.10.104", "vlan10"),
    "02:00:00:00:10:05" => array("C-R05", "10.10.10.105", "vlan10"),
    "02:00:00:00:10:06" => array("C-R06", "10.10.10.106", "vlan10"),
    "02:00:00:00:10:07" => array("C-R07", "10.10.10.107", "vlan10"),
    "02:00:00:00:10:08" => array("C-R08", "10.10.10.108", "vlan10"),
    "02:00:00:00:10:09" => array("C-R09", "10.10.10.109", "vlan10"),
    "02:00:00:00:10:10" => array("C-R10", "10.10.10.110", "vlan10"),
    "02:00:00:00:20:01" => array("C-N01", "10.10.20.101", "vlan20"),
    "02:00:00:00:20:02" => array("C-N02", "10.10.20.102", "vlan20"),
);

/* Limitadores: nombre => tasa en Mbps */
$LIMITERS = array(
    "LL_HOGAR"     => 10,
    "LL_HOGARPLUS" => 20,
    "LL_COMUNIDAD" => 5,
    "LL_NEGOCIO"   => 30,
);

/* Cliente => limiter. Es el mapa que aplica el plan de cada uno. */
$PLANES = array(
    "10.10.10.101" => "LL_HOGAR",
    "10.10.10.102" => "LL_HOGAR",
    "10.10.10.103" => "LL_HOGAR",
    "10.10.10.104" => "LL_HOGAR",
    "10.10.10.105" => "LL_HOGAR",
    "10.10.10.106" => "LL_HOGAR",
    "10.10.10.107" => "LL_HOGARPLUS",
    "10.10.10.108" => "LL_HOGARPLUS",
    "10.10.10.109" => "LL_COMUNIDAD",
    "10.10.10.110" => "LL_COMUNIDAD",
    "10.10.20.101" => "LL_NEGOCIO",
    "10.10.20.102" => "LL_NEGOCIO",
);

$SNMP_COMUNIDAD = "sierra2026";

/* ------------------------------------------------------------------ *
 * 1. LIMPIAR SOLO LO QUE ESTE SCRIPT CREO
 * ------------------------------------------------------------------ */

$borradas = 0;
if (isset($config["filter"]["rule"]) && is_array($config["filter"]["rule"])) {
    $conservar = array();
    foreach ($config["filter"]["rule"] as $r) {
        if (isset($r["descr"]) && strpos($r["descr"], $MARCA) === 0) {
            $borradas++;
            continue;
        }
        $conservar[] = $r;
    }
    $config["filter"]["rule"] = $conservar;
}
echo "reglas previas de este script borradas: $borradas\n";

/* ------------------------------------------------------------------ *
 * 2. WANs Y GESTION
 * ------------------------------------------------------------------ */

foreach ($WANS as $lg => $w) {
    if (!isset($config["interfaces"][$lg])) { $config["interfaces"][$lg] = array(); }
    $config["interfaces"][$lg]["if"] = $w["if"];
    $config["interfaces"][$lg]["descr"] = $w["descr"];
    $config["interfaces"][$lg]["ipaddr"] = $w["ip"];
    $config["interfaces"][$lg]["subnet"] = 30;
    $config["interfaces"][$lg]["enable"] = true;
}

if (!isset($config["interfaces"]["lan"])) { $config["interfaces"]["lan"] = array(); }
$config["interfaces"]["lan"]["if"] = $GESTION["if"];
$config["interfaces"]["lan"]["descr"] = $GESTION["descr"];
$config["interfaces"]["lan"]["ipaddr"] = $GESTION["ip"];
$config["interfaces"]["lan"]["subnet"] = 24;
$config["interfaces"]["lan"]["enable"] = true;

echo "WANs y gestion asignadas\n";

/* ------------------------------------------------------------------ *
 * 3. VLANs SOBRE EL TRONCO
 * ------------------------------------------------------------------ */

if (!isset($config["vlans"]["vlan"]) || !is_array($config["vlans"]["vlan"])) {
    $config["vlans"]["vlan"] = array();
}
/* Quitar solo las VLAN de este proyecto */
$vlan_keep = array();
foreach ($config["vlans"]["vlan"] as $v) {
    if (isset($v["descr"]) && strpos($v["descr"], $MARCA) === 0) { continue; }
    $vlan_keep[] = $v;
}
$config["vlans"]["vlan"] = $vlan_keep;

foreach ($VLANS as $lg => $v) {
    $config["vlans"]["vlan"][] = array(
        "if"    => $lg,
        "tag"   => $v["tag"],
        "pcif"  => $TRONCO,
        "descr" => $MARCA . $v["descr"],
    );
    if (!isset($config["interfaces"][$lg])) { $config["interfaces"][$lg] = array(); }
    $config["interfaces"][$lg]["if"] = $lg;
    $config["interfaces"][$lg]["descr"] = $v["descr"];
    $config["interfaces"][$lg]["ipaddr"] = $v["ip"];
    $config["interfaces"][$lg]["subnet"] = 24;
    $config["interfaces"][$lg]["enable"] = true;
}
echo "VLANs 10/20/40 sobre $TRONCO creadas\n";

/* ------------------------------------------------------------------ *
 * 4. GATEWAYS Y GRUPOS
 * ------------------------------------------------------------------ */

/* Limpiar solo los gateways de este proyecto, y SOLO si no estan referenciados
 * por el grupo que tambien vamos a recrear. El orden importa: primero el grupo,
 * luego los gateways, o pfSense se queda con reglas apuntando a un gateway
 * inexistente y $config queda inconsistente. */
$nombres_gw = array();
foreach ($WANS as $w) { $nombres_gw[] = $w["name"]; }

if (isset($config["gateways"]["gateway_group"]) && is_array($config["gateways"]["gateway_group"])) {
    $config["gateways"]["gateway_group"] = array_values(array_filter(
        $config["gateways"]["gateway_group"],
        function ($g) use ($MARCA) { return strpos($g["name"], $MARCA) !== 0; }
    ));
}

if (isset($config["gateways"]["gateway_item"]) && is_array($config["gateways"]["gateway_item"])) {
    $config["gateways"]["gateway_item"] = array_values(array_filter(
        $config["gateways"]["gateway_item"],
        function ($g) use ($nombres_gw) { return !in_array($g["name"], $nombres_gw, true); }
    ));
}

foreach ($WANS as $lg => $w) {
    $config["interfaces"][$lg]["gateway"] = $w["name"];
    $config["gateways"]["gateway_item"][] = array(
        "interface" => $lg,
        "gateway"   => $w["gw"],
        "name"      => $w["name"],
        "weight"    => 1,
        "ipprotocol" => "inet",
        "descr"     => $MARCA . "Enlace " . $w["descr"],
    );
}
/* Grupos: A+B balanceo, C failover */
if (!isset($config["gateways"]["gateway_group"]) || !is_array($config["gateways"]["gateway_group"])) {
    $config["gateways"]["gateway_group"] = array();
}
$config["gateways"]["gateway_group"] = array_values(array_filter(
    $config["gateways"]["gateway_group"],
    function ($g) use ($MARCA) { return strpos($g["name"], $MARCA) !== 0; }
));
$config["gateways"]["gateway_group"][] = array(
    "name"    => $MARCA . "LOADBALANCE",
    "trigger" => "down",
    "item"    => array(
        array("gateway" => "GW_ISPA", "tier" => 1, "weight" => 1),
        array("gateway" => "GW_ISPB", "tier" => 1, "weight" => 1),
    ),
);
$config["gateways"]["gateway_group"][] = array(
    "name"    => $MARCA . "FAILOVER",
    "trigger" => "down",
    "item"    => array(
        array("gateway" => "GW_ISPC", "tier" => 1, "weight" => 1),
    ),
);
echo "gateways y grupos LOADBALANCE/FAILOVER configurados\n";

/* ------------------------------------------------------------------ *
 * 5. DHCP POR VLAN CON RESERVAS ESTATICAS
 * ------------------------------------------------------------------ */

if (!isset($config["dhcpd"]) || !is_array($config["dhcpd"])) { $config["dhcpd"] = array(); }

foreach ($VLANS as $lg => $v) {
    if (!isset($config["dhcpd"][$lg])) { $config["dhcpd"][$lg] = array(); }
    $config["dhcpd"][$lg]["enable"] = "";
    $config["dhcpd"][$lg]["range"]["from"] = $v["pools"][0];
    $config["dhcpd"][$lg]["range"]["to"]   = $v["pools"][1];
    $config["dhcpd"][$lg]["staticmap"] = array();
}

foreach ($RESERVAS as $mac => $r) {
    list($host, $ip, $lg) = $r;
    $config["dhcpd"][$lg]["staticmap"][] = array(
        "mac"  => $mac,
        "ipaddr" => $ip,
        "hostname" => $host,
        "descr" => $MARCA . $host,
    );
}
echo "DHCP con 12 reservas estaticas configurado\n";

/* ------------------------------------------------------------------ *
 * 6. LIMITADORES DUMMYNET
 * ------------------------------------------------------------------ */

if (!isset($config["limiters"]["limiter"]) || !is_array($config["limiters"]["limiter"])) {
    $config["limiters"]["limiter"] = array();
}
$config["limiters"]["limiter"] = array_values(array_filter(
    $config["limiters"]["limiter"],
    function ($l) use ($LIMITERS) { return !isset($LIMITERS[$l["name"]]); }
));

foreach ($LIMITERS as $nombre => $mbps) {
    $config["limiters"]["limiter"][] = array(
        "name"    => $nombre,
        "bandwidth" => array("bw" => (string)$mbps, "bwunit" => "Mb", "burst" => ""),
        "mask"    => "none",
        "sched"   => "wf2q+",
        "aqm"     => "droptail",
        "pie"     => false,
        "ecn"     => false,
    );
}
echo "4 limitadores dummynet creados\n";

/* ------------------------------------------------------------------ *
 * 7. REGLAS DE FIREWALL
 * ------------------------------------------------------------------ */

/* La clave "descr" NO se puede repetir en $extra: PHP la usaria y la del
 * segundo argumento quedaria pisada. Cada llamada pasa descr una sola vez. */
function regla($iface, $descr, $extra = array()) {
    $r = array(
        "type"       => "pass",
        "interface"  => $iface,
        "ipprotocol" => "inet",
        "descr"      => $descr,
        "statetype"  => "keep state",
    );
    return array_merge($r, $extra);
}

/* IMPORTANTE: pf evalua de arriba a abajo y la PRIMERA coincidencia gana.
 * Por eso los block van ANTES de los pass. Si se pusiera el pass de zona
 * primero, el block de SSH nunca se evaluaria y seria codigo muerto. */

/* 7.1 Bloqueo de administracion desde las VLAN de clientes (FCAPS S).
 * "protocol" => "tcp" es OBLIGATORIO cuando se filtra un puerto: sin el,
 * pfSense no sabe a que protocolo aplica el puerto 22 y descarta la regla. */
$config["filter"]["rule"][] = regla("vlan10", $MARCA . "BLOCK_SSH_GESTION_RES", array(
    "type" => "block",
    "protocol" => "tcp",
    "destination" => array("network" => "10.10.30.0/24", "port" => "22"),
));
$config["filter"]["rule"][] = regla("vlan20", $MARCA . "BLOCK_SSH_GESTION_NEG", array(
    "type" => "block",
    "protocol" => "tcp",
    "destination" => array("network" => "10.10.30.0/24", "port" => "22"),
));

/* 7.2 Limiter individual por cliente: demuestra el plan de cada uno */
foreach ($PLANES as $ip => $limiter) {
    $config["filter"]["rule"][] = regla(
        (strpos($ip, "10.10.20.") === 0 ? "vlan20" : "vlan10"),
        $MARCA . "LIMIT_" . str_replace(".", "", $ip),
        array(
            "source" => array("address" => $ip),
            "defaultqueue" => $limiter,
            "ackqueue" => $limiter,
        )
    );
}

/* 7.3 Pase por zona: al final, porque es el comodin */
$config["filter"]["rule"][] = regla("vlan10", $MARCA . "PASS_RESIDENCIAL");
$config["filter"]["rule"][] = regla("vlan20", $MARCA . "PASS_NEGOCIOS");
$config["filter"]["rule"][] = regla("vlan40", $MARCA . "PASS_SERVICIOS");
$config["filter"]["rule"][] = regla("lan",    $MARCA . "PASS_GESTION");

echo "reglas de firewall creadas\n";

/* ------------------------------------------------------------------ *
 * 8. SNMP
 * ------------------------------------------------------------------ */

$config["snmpd"]["enable"] = "";
$config["snmpd"]["syslocation"] = "SierraNet Culiacan";
$config["snmpd"]["rocommunity"] = $SNMP_COMUNIDAD;

/* ------------------------------------------------------------------ *
 * 9. GUARDAR
 * ------------------------------------------------------------------ */

write_config("SierraNet v2: VLANs, DHCP con reservas, limiters, gateway groups");
echo "\nconfig.xml guardado. Ahora:\n";
echo "  rm -f /tmp/config.cache && /etc/rc.reload_all\n";
echo "  pfctl -sr | wc -l\n";
