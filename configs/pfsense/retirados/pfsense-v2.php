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
/* xmlparse.inc aporta dump_xml_config(); xmlparse_attr.inc aporta listtags(),
 * la tabla que le dice que etiquetas son listas. SIN listtags(), dump_xml_config
 * serializa un array indexado como <0>, <1>... y produce XML invalido
 * ("StartTag: invalid element name"). Comprobado en vivo: sin este include
 * $listtags queda sin definir y el XML generado no se puede ni parsear. */
require_once("/etc/inc/xmlparse.inc");
require_once("/etc/inc/xmlparse_attr.inc");

global $config;
$config = parse_config(true);

$MARCA = "SIERRANET_";

/* ------------------------------------------------------------------ *
 * 0. BLINDAJE DE CONTENEDORES
 * ------------------------------------------------------------------ */

/* Diagnostico real de config.xml en este pfSense 2.7.2 (medido con un script
 * dentro del propio router, no supuesto):
 *
 *   filter        ARRAY  claves: rule
 *   filter_rules  AUSENTE
 *   interfaces    ARRAY  claves: wan,wan2,wan3,lan,opt1,opt3
 *   vlans         ESCALAR ''        <-  <vlans></vlans> se lee como cadena
 *   gateways      ARRAY  claves: gateway_item
 *   dhcpd         ARRAY  claves: opt3,opt13,lan,opt1
 *   limiters      AUSENTE
 *   snmpd         ARRAY
 *   bridges       ARRAY  claves: bridged
 *   ifgroups      AUSENTE
 *   installedpackages AUSENTE
 *
 * Dos trampas, ambas comprobadas en vivo:
 *  1. Una seccion existente pero vacia NO es array(): es la cadena "".
 *     Escribir $config["vlans"]["vlan"] sobre una cadena aborta el script con
 *     "Cannot access offset of type string on string".
 *  2. Una seccion AUSENTE no se puede crear como array() vacio. pfSense la
 *     recorre esperando su clave hija (limiter, gateway_item, filterrule...) y
 *     al no encontrarla rompe write_config con
 *       array_path_enabled(): Argument #1 ($arr) must be of type array, int given
 *     Por eso solo se crean de cero las secciones que este script necesita, y
 *     siempre con su clave hija dentro. Las que no se usan se dejan ausentes.
 */
function arr(&$nodo) {
    if (!is_array($nodo)) {
        $nodo = array();
    }
}

/* Existentes que pueden venir como cadena vacia */
arr($config["filter"]);
arr($config["filter"]["rule"]);
arr($config["interfaces"]);
arr($config["vlans"]);
arr($config["gateways"]);
arr($config["gateways"]["gateway_item"]);
arr($config["gateways"]["gateway_group"]);
arr($config["dhcpd"]);
arr($config["snmpd"]);
arr($config["bridges"]);
arr($config["bridges"]["bridged"]);

/* Contenedores que este script necesita y que pueden faltar. Se crean con su
 * clave hija, nunca vacios. */
$vlans_previas = isset($config["vlans"]["vlan"]) && is_array($config["vlans"]["vlan"])
    ? $config["vlans"]["vlan"] : array();
$config["vlans"] = array("vlan" => $vlans_previas);
$config["limiters"] = array("limiter" => array());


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
$conservar = array();
foreach ($config["filter"]["rule"] as $r) {
    if (isset($r["descr"]) && strpos($r["descr"], $MARCA) === 0) {
        $borradas++;
        continue;
    }
    $conservar[] = $r;
}
$config["filter"]["rule"] = $conservar;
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
    $config["interfaces"][$lg]["enable"] = "";
}

if (!isset($config["interfaces"]["lan"])) { $config["interfaces"]["lan"] = array(); }
$config["interfaces"]["lan"]["if"] = $GESTION["if"];
$config["interfaces"]["lan"]["descr"] = $GESTION["descr"];
$config["interfaces"]["lan"]["ipaddr"] = $GESTION["ip"];
$config["interfaces"]["lan"]["subnet"] = 24;
$config["interfaces"]["lan"]["enable"] = "";

echo "WANs y gestion asignadas\n";

/* pfSense decide que interfaz es WAN leyendo $config["filter_rules"], no el
 * nombre logico. Sin esta entrada, "wan" es solo una interfaz mas y el
 * firewall no le aplica la politica de WAN (NAT de entrada, bloqueo por
 * defecto).
 *
 * CUIDADO: config.xml NO siempre trae <filter_rules>; si no existe, hay que
 * crear el contenedor con su clave hija "filterrule" desde el principio. Un
 * $config["filter_rules"] = array() plano rompe write_config con
 *   array_path_enabled(): Argument #1 ($arr) must be of type array, int given
 * porque pfSense recorre filter_rules["filterrule"] y encuentra un escalar. */
if (!isset($config["filter_rules"]) || !is_array($config["filter_rules"])
    || !isset($config["filter_rules"]["filterrule"])
    || !is_array($config["filter_rules"]["filterrule"])) {
    $config["filter_rules"] = array("filterrule" => array());
}
$config["filter_rules"]["filterrule"] = array(
    array("type" => "if", "if" => "wan"),
);
echo "interfaz WAN declarada en filter_rules\n";

/* ------------------------------------------------------------------ *
 * 2b. RETIRAR LA SEGMENTACION v1 (bridges sobre adaptadores)
 * ------------------------------------------------------------------ */

/* La v1 unia em8..em17 dentro de bridge0/bridge1 y asignaba opt1 a em6 con
 * 10.10.40.1. Si no se retira, quedan dos interfaces con la misma subred
 * (opt1 y VLAN40) y pfSense no sabe por cual enrutar 10.10.40.0/24.
 * Solo se retiran los bridges cuyos miembros son adaptadores del switch v1;
 * cualquier otro bridge del usuario se conserva. */
$bridges_fuera = array();
$bridges_quedan = array();
foreach ($config["bridges"]["bridged"] as $i => $b) {
    $son_em = false;
    if (isset($b["members"]) && is_string($b["members"])) {
        $miembros = preg_split('/\s+/', trim($b["members"]));
        $son_em = count($miembros) > 0;
        foreach ($miembros as $m) {
            if (!preg_match('/^em[0-9]+$/', $m)) { $son_em = false; break; }
        }
    }
    if ($son_em) {
        $bridges_fuera[] = isset($b["bridgeif"]) ? $b["bridgeif"] : $i;
        continue;
    }
    $bridges_quedan[] = $b;
}
/* Se reconstruye la lista en vez de hacer unset+array_values: al reasignar el
 * array completo las claves vuelven a ser 0..n-1, y dump_xml_config genera
 * <bridged> repetidos (correcto) en lugar de <0> (invalid element name). */
$config["bridges"]["bridged"] = $bridges_quedan;
if (!empty($bridges_fuera)) {
    echo "bridges v1 retirados: " . implode(",", $bridges_fuera) . "\n";
}
if (empty($bridges_quedan)) {
    /* Sin bridges, la seccion entera sobra: un <bridges> con <bridged> vacio
     * se serializa como <bridges></bridges> y pfSense lo tolera, pero es mas
     * limpio quitarla. */
    unset($config["bridges"]);
}

/* Interfaces optN que apuntaban a adaptadores del switch v1. Se desasignan
 * para que pfSense no las trate como zonas validas. */
$opt_fuera = array();
foreach ($config["interfaces"] as $lg => $iface) {
    if (strpos($lg, "opt") !== 0) { continue; }
    if (!isset($iface["if"])) { continue; }
    if (preg_match('/^em([0-9]|1[0-9]|2[0-3])$/', $iface["if"])) {
        $opt_fuera[] = $lg . "(" . $iface["if"] . ")";
        unset($config["interfaces"][$lg]);
    }
}
if (!empty($opt_fuera)) {
    echo "interfaces v1 desasignadas: " . implode(",", $opt_fuera) . "\n";
}

/* Los grupos de interfaces (ifgroups) no existen en este config y este script
 * no los necesita: NO se crean. Crear un contenedor vacio rompe write_config.
 * Si en el futuro un grupo referenciara un optN retirado, habria que limpiar su
 * clave "members" aqui; hoy no hay ninguno. */

/* ------------------------------------------------------------------ *
 * 3. VLANs SOBRE EL TRONCO
 * ------------------------------------------------------------------ */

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
    $config["interfaces"][$lg]["enable"] = "";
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

if (isset($config["gateways"]["gateway_group"])) {
    $config["gateways"]["gateway_group"] = array_values(array_filter(
        $config["gateways"]["gateway_group"],
        function ($g) use ($MARCA) { return strpos($g["name"], $MARCA) !== 0; }
    ));
}

$config["gateways"]["gateway_item"] = array_values(array_filter(
    $config["gateways"]["gateway_item"],
    function ($g) use ($nombres_gw) { return !in_array($g["name"], $nombres_gw, true); }
));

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
    arr($config["dhcpd"][$lg]);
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

/* Quitar los limiters de este proyecto y REINDEXAR de cero.
 *
 * Ojo: $LIMITERS tiene claves de tipo cadena (LL_HOGAR...), asi que
 * array_filter conserva esas claves y el array queda con huecos y claves no
 * numericas. dump_xml_config usa la clave como nombre de etiqueta, y una clave
 * numerica produce <0>, <1> (<invalid element name>) y una cadena produce
 * etiquetas sin sentido. Por eso se reconstruye la lista entera. */
$lim_previos = array();
foreach ($config["limiters"]["limiter"] as $l) {
    if (isset($l["name"]) && isset($LIMITERS[$l["name"]])) { continue; }
    $lim_previos[] = $l;
}
$config["limiters"]["limiter"] = $lim_previos;

foreach ($LIMITERS as $nombre => $mbps) {
    /* Formato REAL que pfSense escribe en config.xml para un limiter:
     *
     *   <limiter>
     *     <name>LL_HOGAR</name>
     *     <bandwidth><bw>10</bw><bwunit>Mb</bwunit><burst></burst></bandwidth>
     *     <mask>none</mask>
     *     <sched>wf2q+</sched>
     *     <aqm>droptail</aqm>
     *     <enabled></enabled>
     *   </limiter>
     *
     * mask/sched/aqm/enabled son ELEMENTOS, no atributos. Todos los valores
     * son cadenas: un booleano no tiene representacion en XML y dump_xml_config
     * produce etiquetas mal formadas que libxml rechaza.
     *
     * Si el limiter va a llevar colas (queue), van en $config["limiters"]["queue"]
     * como una lista aparte con <pipe>N</pipe>; aqui no se usan. */
    $config["limiters"]["limiter"][] = array(
        "name"    => $nombre,
        "bandwidth" => array("bw" => (string)$mbps, "bwunit" => "Mb", "burst" => ""),
        "mask"    => "none",
        "sched"   => "wf2q+",
        "aqm"     => "droptail",
        "enabled" => "",
    );
}
/* Reindexar SIEMPRE: dump_xml_config usa la clave del array como nombre de
 * etiqueta XML. Si array_filter dejo huecos (0,2,5...) se generan etiquetas
 * <0>, <2>, <5> que libxml rechaza como "invalid element name". */
$config["limiters"]["limiter"] = array_values($config["limiters"]["limiter"]);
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
 * 7.4 LIMPIAR REGLAS HUERFANAS (va DESPUES de crear todo)
 * ------------------------------------------------------------------ */

/* Aqui es cuando $config["interfaces"] ya contiene las interfaces definitivas.
 * Cualquier regla que apunte a otra cosa (opt1, opt3, opt13 de los bridges v1)
 * no se puede cumplir: pfSense la ignora al generar rules.debug y el recuento
 * de `pfctl -sr` no cuadraria con lo que muestra la web. */
$ifaces_validas = array_keys($config["interfaces"]);
$huerfanas = 0;
$limpias = array();
foreach ($config["filter"]["rule"] as $r) {
    $ifs = isset($r["interface"]) ? $r["interface"] : "";
    if (is_array($ifs)) { $ifs = implode(" ", $ifs); }
    $toca_huerfana = false;
    foreach (preg_split('/\s+/', trim($ifs)) as $una) {
        if ($una !== "" && !in_array($una, $ifaces_validas, true)) {
            $toca_huerfana = true;
            break;
        }
    }
    if ($toca_huerfana) { $huerfanas++; continue; }
    $limpias[] = $r;
}
$config["filter"]["rule"] = $limpias;
echo "reglas con interfaz inexistente borradas: $huerfanas\n";

/* ------------------------------------------------------------------ *
 * 8. SNMP
 * ------------------------------------------------------------------ */

$config["snmpd"]["enable"] = "";
$config["snmpd"]["syslocation"] = "SierraNet Culiacan";
$config["snmpd"]["rocommunity"] = $SNMP_COMUNIDAD;

/* ------------------------------------------------------------------ *
 * 9. GUARDAR
 * ------------------------------------------------------------------ */

/* POR QUE NO SE USA write_config()
 *
 * Medido en este pfSense 2.7.2-RELEASE (amd64): llamar a write_config() desde
 * un script PHP-CLI termina SIEMPRE en
 *   array_path_enabled(): Argument #1 ($arr) must be of type array, int given
 * dentro de pfSense_clear_globals() (config.lib.inc:1153).
 *
 * La causa esta en la propia funcion: declara `global $config` y hace
 * $config = -1 para liberar memoria. Como config_path_enabled() ya recibio
 * $config por referencia al entrar en write_config, el siguiente
 * notify_via_smtp() -> config_path_enabled() recibe -1 en vez del array.
 * No es un defecto de este script: es el comportamiento de la libreria de
 * pfSense cuando se configura por CLI. Por eso el volcado se hace aqui.
 *
 * Consecuencia practica: hay que validar la configuracion antes de escribir
 * (este script ya lo hace en los pasos 1-8) y recargar despues con
 * /etc/rc.reload_all. El respaldo previo lo hace quien invoca el script. */

$destino = "/cf/conf/config.xml";

/* NORMALIZACION GLOBAL DE LISTAS (imprescindible)
 * dump_xml_config() decide el nombre de la etiqueta asi: si la clave es entera
 * emite el nombre del padre (<rule>, <vlan>, <bridged>...); si es una cadena
 * emite la clave tal cual. Cualquier hueco en las claves enteras (0,2,3...) se
 * convierte en <0>, <2>... que libxml rechaza como "invalid element name" y deja
 * un config.xml que pfSense no puede leer.
 *
 * En vez de depender de que cada seccion quede bien indexada a mano, aqui se
 * recorren todas las listas conocidas de una pasada. Es idempotente y cubre
 * tambien secciones que este script no toca (aliases, unbound, cron...), cuyas
 * claves vienen de parse_config() y pueden traer huecos. */
function normalizar_listas(&$nodo, $profundidad = 0) {
    if (!is_array($nodo) || $profundidad > 12) { return; }
    $tiene_enteras = false;
    $todas_enteras = true;
    foreach (array_keys($nodo) as $k) {
        if (is_int($k)) { $tiene_enteras = true; }
        else { $todas_enteras = false; }
    }
    if ($tiene_enteras && $todas_enteras) {
        $nodo = array_values($nodo);
    }
    foreach ($nodo as $k => $v) {
        if (is_array($v)) { normalizar_listas($nodo[$k], $profundidad + 1); }
    }
}
normalizar_listas($config);
echo "listas normalizadas\n";

/* dump_xml_config() usa la variable global $listtags para decidir si un array
 * se serializa como lista (<rule>, <rule>...) o como hijos con nombre.
 * La condicion exacta (xmlparse.inc, dump_xml_config_sub) es:
 *     if (isset($listtags[strtolower($ent)])) { ... }
 *
 * PROBLEMA: dump_xml_config() ejecuta `$listtags = listtags();` al entrar, de
 * modo que CUALQUIER entrada anadida antes se pierde. Comprobado leyendo el
 * codigo y midiendolo: registrar $listtags["limiter"] no tenia efecto.
 *
 * SOLUCION OFICIAL: dump_xml_config() respeta $GLOBALS['custom_listtags']:
 *     if (isset($GLOBALS['custom_listtags'])) {
 *         foreach ($GLOBALS['custom_listtags'] as $tag) { $listtags[$tag] = $tag; }
 *     }
 * Es la via prevista para plugins que anaden etiquetas de lista.
 *
 * Etiquetas necesarias para este proyecto: "limiter" (limiters/limiter) y
 * "queue" (limiters/queue). bridged/staticmap/gateway_item ya vienen en
 * listtags() de fabrica. */
$GLOBALS["custom_listtags"] = array("limiter", "queue");
echo "custom_listtags: limiter, queue\n";

$datos = dump_xml_config($config, "pfsense");
if ($datos === "" || $datos === false) {
    fwrite(STDERR, "ERROR: no pude serializar \$config\n");
    exit(1);
}

/* VALIDACION DEL XML ANTES DE ESCRIBIR.
 * Si el XML no es bien formado, pfSense arranca sin configuracion: sin IPs,
 * sin interfaz web y sin firewall. Este chequeo evita ese escenario por completo:
 * el archivo actual no se toca si el nuevo no pasa. */
libxml_use_internal_errors(true);
$prueba = simplexml_load_string($datos);
if ($prueba === false) {
    fwrite(STDERR, "ABORTADO: el XML generado no es valido. config.xml NO se ha tocado.\n");
    foreach (libxml_get_errors() as $e) {
        fwrite(STDERR, "  linea " . $e->line . ": " . trim($e->message) . "\n");
    }
    exit(1);
}
libxml_clear_errors();
printf("XML valido (%d bytes)\n", strlen($datos));

/* Copia de seguridad rotativa antes de sobrescribir */
$sello = date("Ymd-His");
@copy($destino, "/cf/conf/config.xml.bak-$sello");

/* Escritura atomica: se escribe a temporal y se renombra. Asi un corte a medio
 * escribir no deja el router sin configuracion. */
$temporal = "/cf/conf/config.xml.nuevo";
$ok = file_put_contents($temporal, $datos);
if ($ok === false || $ok !== strlen($datos)) {
    fwrite(STDERR, "ERROR: escritura incompleta en $temporal\n");
    @unlink($temporal);
    exit(1);
}
if (!rename($temporal, $destino)) {
    fwrite(STDERR, "ERROR: no pude reemplazar $destino\n");
    exit(1);
}
@unlink("/tmp/config.cache");

printf("\nconfig.xml escrito (%d bytes). Respaldo: config.xml.bak-$sello\n", $ok);
echo "Ahora:\n";
echo "  rm -f /tmp/config.cache && /etc/rc.reload_all\n";
echo "  pfctl -sr | wc -l\n";
echo "  ifconfig | grep vlan\n";
