"""Genera el config.xml de SierraNet v2 partiendo del config DEFAULT real de
pfSense CE 2.7.2 y valida cada seccion contra el codigo fuente de pfSense.

ESTRATEGIA (2026-11-29)
  Las sesiones anteriores fallaron por la misma razon: el config.xml no
  seguia el formato que pfSense realmente espera. Se perdieron horas con php
  dentro del router, con write_config() roto y con capturas de pantalla.
  Este generador hace lo contrario: parte de la plantilla canonica del router
  (/conf.default/config.xml, extraida del propio pfSense) y solo SUSTITUYE las
  secciones que gestionamos. Lo que no tocamos (rrd, widgets, unbound, bogons,
  etc.) se conserva tal cual lo escribio pfSense.

  Los datos NO viven aqui: se leen de esquema.json (unica fuente de verdad).
  Si hay una IP, una MAC o un nombre de gateway en este archivo, es un error.

MECANISMO REAL DE pfSense (verificado en el codigo v2.7.2, no supuesto)
  1. interface_configure()  (interfaces.inc:3994)
         if (!isset($wancfg['enable'])) return;     <- sin <enable/> NO se configura
  2. interface_configure()  (interfaces.inc:4229)
         if (is_ipaddrv4(ipaddr) && subnet <> "") setaddress(...)
  3. Ruta por defecto  (gwlb.inc:1565)
         if ($gateway['name'] == $ifcfg['gateway'])
         <- <gateway> es el NOMBRE del gateway_item, NO su IP.
         Sin <defaultgw4> no se instala la ruta por defecto aunque existan
         los grupos.
  4. filter_generate_optcfg_array()  (filter.inc:1358)
         $oic['descr'] = $ifdetail;                 <- el descr ES el nombre en pf
         if (!does_interface_exist($oic['if'])) continue;
  5. Limiters  (shaper.inc:4145 build_rules, filter.inc:3636)
         <dnshaper><queue><pipe>  ->  "pipe N config bw Xb ..."
         la regla usa dnpipe:  "dnpipe ( NOMBRE )"
         OJO: defaultqueue/ackqueue son ALTQ, NO dummynet.
  6. Restaurar  (config.lib.inc:210 restore_backup)
         copia a /cf/conf/config.xml y borra /tmp/config.cache
         Sin borrar el cache, pfSense sigue usando el config viejo
         (parse_config, config.lib.inc:111).
  7. WebGUI https sin certificado -> cert_create_selfsigned() automatico
     (system.inc:1651). No hace falta incluirlo.

USO
  python -I scripts/esquema_a_json.py
  python -I scripts/gen_pfsense_config.py --base respaldos/config-default-pfsense-2.7.2.xml \
         --out configs/pfsense/pfsense-v2.xml --password sierra2026
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import pathlib
import sys
import xml.etree.ElementTree as ET

MARCA = "SIERRANET"

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ESQ = RAIZ / "esquema.json"

# Sufijo que lleva el descr de una VLAN segun su zona (ESQUEMA.md, seccion 2).
# No es un dato de red: es la convencion de nombres que espera el validador.
SUFIJO_VLAN = {"Residencial": "RES", "Negocios": "NEG", "Servicios": "SRV"}


def cargar() -> dict:
    if not ESQ.exists():
        raise SystemExit(
            f"no existe {ESQ}. Ejecuta primero:\n"
            f"  python -I scripts/esquema_a_json.py")
    return json.loads(ESQ.read_text(encoding="utf-8"))


@dataclasses.dataclass
class Tablas:
    wans: list
    vlans: list
    reservas: list
    limiters: list
    planes: dict
    reglas: list
    grupo_defecto: str
    tronco: str
    gestion_if: str
    gestion_ip: str
    gestion_prefijo: str
    gestion_descr: str
    snmp: str
    snmp_bindip: str
    dns: str
    hostname: str
    dominio: str
    admin_usuario: str


def construir_tablas(esq: dict) -> Tablas:
    """Traduce esquema.json a las tuplas que usan las funciones de abajo.

    wans     (logica, dev, descr, ip, prefijo, gw_ip, nombre_gw, grupo)
    vlans    (logica, tag, descr, ip, prefijo, pool_desde, pool_hasta)
    reservas (host, mac, ip, logica)
    limiters (nombre, mbps, cola, descripcion)
    """
    wans, vlans = [], []
    for s in esq["subredes"]:
        if s["if_logica"].startswith("wan"):
            # El descr sale del esquema (columna Descr), no de la zona: la
            # zona se llama "WAN1" pero la interfaz en pfSense es "WAN1ISPA".
            wans.append((s["if_logica"], s["if_fisica"],
                         s["descr"] or s["zona"].upper(),
                         s["ip"], str(s["prefijo"]), s["gw_ip"], s["gw_nombre"],
                         s["grupo"]))
        elif s["vlan"] is not None:
            vlans.append((s["if_logica"], str(s["vlan"]),
                          s["descr"] or f"VLAN{s['vlan']}{SUFIJO_VLAN[s['zona']]}",
                          s["ip"], str(s["prefijo"]),
                          s["pool_desde"], s["pool_hasta"]))

    reservas, planes = [], {}
    for c in esq["clientes"]:
        vac = next(s["if_logica"] for s in esq["subredes"] if s["vlan"] == c["vlan"])
        reservas.append((c["host"], c["mac"], c["ip"], vac))
        planes[c["ip"]] = c["limiter"]

    limiters = [(l["nombre"], l["mbps"], l["cola"], l["nombre"])
                for l in esq["limiters"]]

    tronco = next(s["if_fisica"].split(".")[0]
                  for s in esq["subredes"] if s["vlan"] is not None)
    gest = next(s for s in esq["subredes"] if s["zona"] == "Gestion")

    snmp = next(c["contrasena"] for c in esq["credenciales"]
                if "SNMP" in c["sistema"])
    # Interfaz logica donde bsnmpd abre UDP/161 (campo <bindip>).
    snmp_bindip = esq["identificadores"]["SNMP: interfaz de escucha"]
    # El bindip es un NOMBRE LOGICO de interfaz, no una IP ni un emN: pfSense
    # busca la interfaz por esa clave en $config['interfaces']. Si se escribe
    # la IP, bsnmpd arranca pero no abre el puerto.
    if not any(s["if_logica"] == snmp_bindip for s in esq["subredes"]):
        raise SystemExit(
            f'ESQUEMA.md: "SNMP: interfaz de escucha" = {snmp_bindip!r} no es '
            f'ninguna interfaz logica de la seccion 2: '
            f'{[s["if_logica"] for s in esq["subredes"]]}')
    dns = next(d["bind"] for d in esq["dns"]
               if "DNS" in d["servicio"] and " " not in d["bind"])
    hostname, _, dominio = esq["identificadores"]["Dominio interno"].partition(".")
    admin = next(c["usuario"] for c in esq["credenciales"]
                 if c["sistema"].startswith("pfSense WebGUI"))

    return Tablas(
        wans=wans, vlans=vlans, reservas=reservas, limiters=limiters,
        planes=planes, reglas=esq["reglas"],
        grupo_defecto=esq["identificadores"]["Grupo de gateway por defecto"],
        tronco=tronco,
        gestion_if=gest["if_fisica"], gestion_ip=gest["ip"],
        gestion_prefijo=str(gest["prefijo"]),
        gestion_descr=gest["descr"] or gest["zona"].upper(),
        snmp=snmp, snmp_bindip=snmp_bindip, dns=dns, hostname=hostname,
        dominio=dominio, admin_usuario=admin)


# ---------------------------------------------------------------------------
# utilidades XML sobre ElementTree
# ---------------------------------------------------------------------------

def limpiar(padre: ET.Element, nombre: str) -> ET.Element:
    """Elimina la seccion si existe y la recrea vacia."""
    old = padre.find(nombre)
    if old is not None:
        padre.remove(old)
    return ET.SubElement(padre, nombre)


def txt(padre: ET.Element, nombre: str, valor) -> ET.Element:
    n = ET.SubElement(padre, nombre)
    n.text = "" if valor is None else str(valor)
    return n


def vacio(padre: ET.Element, nombre: str) -> ET.Element:
    """Elemento con texto vacio: <enable></enable> (pfSense lo usa como flag)."""
    return txt(padre, nombre, "")


# ---------------------------------------------------------------------------
# secciones
# ---------------------------------------------------------------------------

def poner_system(raiz: ET.Element, password_hash: str, t: Tablas) -> None:
    sis = raiz.find("system")
    if sis is None:
        sis = ET.SubElement(raiz, "system")

    def setear(nombre, valor, forzar=False):
        n = sis.find(nombre)
        if n is None:
            n = ET.SubElement(sis, nombre)
        if forzar or not n.text:
            n.text = valor

    setear("hostname", t.hostname, forzar=True)
    setear("domain", t.dominio, forzar=True)
    setear("timezone", "America/Mazatlan", forzar=True)
    setear("language", "es_MX.UTF-8", forzar=True)
    setear("dnsserver", t.dns, forzar=True)

    # WebGUI: https y SSH habilitado
    gui = sis.find("webgui")
    if gui is None:
        gui = ET.SubElement(sis, "webgui")
    for k, v in (("protocol", "https"), ("port", "443")):
        n = gui.find(k)
        if n is None:
            n = ET.SubElement(gui, k)
        n.text = v

    # Usuario administrador con hash bcrypt (pfSense usa password_verify()).
    usuarios = sis.find("user")
    if usuarios is not None:
        sis.remove(usuarios)
    usr = ET.SubElement(sis, "user")
    txt(usr, "name", t.admin_usuario)
    txt(usr, "descr", "System Administrator")
    txt(usr, "scope", "system")
    txt(usr, "groupname", "admins")
    txt(usr, "bcrypt-hash", password_hash)
    txt(usr, "uid", "0")

    grupos = sis.find("group")
    if grupos is not None:
        sis.remove(grupos)
    grp = ET.SubElement(sis, "group")
    txt(grp, "name", "admins")
    txt(grp, "gid", "1999")
    txt(grp, "scope", "system")
    txt(grp, "description", "System Administrators")
    priv = ET.SubElement(grp, "priv")
    priv.text = "page-all"


def poner_interfaces(raiz: ET.Element, t: Tablas) -> None:
    ifs = limpiar(raiz, "interfaces")

    for logica, dev, descr, ip, pref, _gw_ip, nombre_gw, _grupo in t.wans:
        n = ET.SubElement(ifs, logica)
        vacio(n, "enable")
        txt(n, "if", dev)
        txt(n, "descr", descr)
        txt(n, "ipaddr", ip)
        txt(n, "subnet", pref)
        # OJO: pfSense compara con $gateway['name'] (gwlb.inc:1565). Escribir
        # aqui la IP deja la interfaz sin ruta por defecto.
        txt(n, "gateway", nombre_gw)

    lan = ET.SubElement(ifs, "lan")
    vacio(lan, "enable")
    txt(lan, "if", t.gestion_if)
    txt(lan, "descr", t.gestion_descr)
    txt(lan, "ipaddr", t.gestion_ip)
    txt(lan, "subnet", t.gestion_prefijo)

    for logica, tag, descr, ip, pref, _d, _h in t.vlans:
        n = ET.SubElement(ifs, logica)
        vacio(n, "enable")          # imprescindible: interfaces.inc:3994
        txt(n, "if", f"{t.tronco}.{tag}")   # el nombre real de la VLAN (em8.10)
        txt(n, "descr", descr)
        txt(n, "ipaddr", ip)
        txt(n, "subnet", pref)      # imprescindible: interfaces.inc:4229


def poner_vlans(raiz: ET.Element, t: Tablas) -> None:
    """VLANs 802.1Q sobre el tronco.

    OJO (bug historico, verificado en interfaces.inc:267):
        vlan_interface() devuelve "{$vlan['if']}.{$vlan['tag']}"
    Es decir, <if> es la interfaz PADRE fisica (em8), no el nombre logico.
    Si se pone <if>vlan10</if>, pfSense crea una VLAN llamada "vlan10.10"
    con parent <none> y la configuracion no funciona.
    <vlanif> es el nombre resultante (em8.10) y es el que se asigna en
    <interfaces><vlan10><if>.
    """
    vl = limpiar(raiz, "vlans")
    for _logica, tag, descr, _ip, _pref, _d, _h in t.vlans:
        n = ET.SubElement(vl, "vlan")
        txt(n, "if", t.tronco)               # interfaz PADRE
        txt(n, "tag", tag)
        txt(n, "pcp", "0")
        txt(n, "vlanif", f"{t.tronco}.{tag}")  # nombre real: em8.10
        txt(n, "descr", f"{MARCA}_{descr}")


def poner_gateways(raiz: ET.Element, t: Tablas) -> None:
    gws = limpiar(raiz, "gateways")
    for logica, _dev, descr, _ip, _pref, gw_ip, nombre, _grupo in t.wans:
        gi = ET.SubElement(gws, "gateway_item")
        txt(gi, "interface", logica)
        txt(gi, "gateway", gw_ip)
        txt(gi, "name", nombre)
        txt(gi, "weight", "1")
        txt(gi, "ipprotocol", "inet")
        txt(gi, "descr", f"{MARCA} Enlace {descr}")

    # Los miembros se agrupan por la columna Grupo del esquema (seccion 2).
    # Antes se derivaban del ORDEN de las filas: reordenar la tabla invertia
    # el balanceo y los validadores no lo detectaban.
    grupos: list[tuple[str, list[str]]] = []
    vistos: dict[str, list[str]] = {}
    for w in t.wans:
        if w[7]:
            vistos.setdefault(w[7], []).append(w[6])
    for nombre_grupo, miembros in vistos.items():
        grupos.append((nombre_grupo, miembros))

    for gname, miembros in grupos:
        gg = ET.SubElement(gws, "gateway_group")
        txt(gg, "name", gname)
        txt(gg, "trigger", "down")
        for gw in miembros:
            # OJO: <item> es una CADENA "GW|nivel|vip", no un bloque con hijos.
            # pfSense hace explode("|", $item) en gwlb.inc:1274; si se escribe
            # como sub-elementos, explode() recibe un array y aborta con
            # "Argument #2 ($string) must be of type string, array given",
            # dejando sin aplicar TODA la configuracion.
            txt(gg, "item", f"{gw}|1|")

    if grupos:
        # Sin defaultgw4 no hay ruta por defecto aunque existan los grupos.
        # Sale de §1 del esquema, NO de la primera fila de la tabla: reordenar
        # §2 cambiaba el enrutamiento sin que ningun validador lo notara.
        defecto = t.grupo_defecto
        if defecto not in {g[0] for g in grupos}:
            raise SystemExit(
                f"el grupo por defecto {defecto!r} de ESQUEMA.md no es ninguno "
                f"de los declarados en la columna Grupo: {[g[0] for g in grupos]}")
        txt(gws, "defaultgw4", defecto)


def poner_dhcpd(raiz: ET.Element, t: Tablas) -> None:
    dh = limpiar(raiz, "dhcpd")
    for logica, _tag, _descr, _ip, _pref, desde, hasta in t.vlans:
        n = ET.SubElement(dh, logica)
        vacio(n, "enable")
        r = ET.SubElement(n, "range")
        txt(r, "from", desde)
        txt(r, "to", hasta)
        for host, mac, ip, vl in t.reservas:
            if vl != logica:
                continue
            m = ET.SubElement(n, "staticmap")
            txt(m, "mac", mac)
            txt(m, "ipaddr", ip)
            txt(m, "hostname", host)
            txt(m, "descr", f"{MARCA} {host}")


def poner_limiters(raiz: ET.Element, t: Tablas) -> None:
    """Dummynet: un <queue> POR CADA limiter, sin envoltorio <pipe>.

    OJO (bug real, verificado en xmlparse.inc:29-49 y shaper.inc:5408):
        'queue' y 'pipe' son LISTTAGS en pfSense. Escribir
            <dnshaper><queue><pipe><name>NOMBRE</name>
        hace que el parser produzca
            $config['dnshaper']['queue'][0]['pipe'][0]['name']
        pero read_dummynet_config() itera
            $config['dnshaper']['queue']  y exige $conf['name']
        -> nunca encuentra el nombre, descarta todos los pipes y
           /tmp/rules.limiter no se genera (los limiters no existen).
    Como 'queue' ya es la lista, cada limiter es un <queue> hermano:
            <dnshaper><queue><name>NOMBRE</name>...</queue></dnshaper>
    """
    dn = limpiar(raiz, "dnshaper")
    for i, (nombre, mbps, qlimit, descr) in enumerate(t.limiters, start=1):
        cola = ET.SubElement(dn, "queue")   # un <queue> por limiter
        txt(cola, "name", nombre)
        txt(cola, "number", str(i))
        txt(cola, "enabled", "on")
        txt(cola, "qlimit", str(qlimit))
        txt(cola, "aqm", "droptail")
        txt(cola, "description", f"{MARCA} {descr}")
        bw = ET.SubElement(cola, "bandwidth")
        item = ET.SubElement(bw, "item")
        txt(item, "bw", str(mbps))
        txt(item, "bwscale", "Mb")
        txt(item, "bwsched", "none")


def poner_reglas(raiz: ET.Element, t: Tablas) -> None:
    """Reglas de filtro tal cual las declara esquema.json (seccion 8).

    No se escribe <filter_rules>: no es una seccion del config.xml de
    pfSense 2.7.2. El tipo de cada interfaz ya lo fijan las claves
    <wan>/<wan2>/<wan3> dentro de <interfaces>.
    """
    fl = limpiar(raiz, "filter")
    # Ordenar por la columna Orden, no por la posicion fisica de las filas:
    # "primera coincidencia gana" y los dos bloqueos de SSH tienen que ir antes
    # que cualquier pass. Si alguien mueve una fila de la seccion 7, el orden
    # de la regla no cambia.
    for r in sorted(t.reglas, key=lambda x: x.get("orden") or 0):
        n = ET.SubElement(fl, "rule")
        txt(n, "type", r["accion"])
        txt(n, "interface", r["interfaz"])
        txt(n, "ipprotocol", "inet")
        if r["proto"] != "any":
            txt(n, "protocol", r["proto"])
        txt(n, "descr", r["descr"])
        if r["accion"] == "pass":
            txt(n, "statetype", "keep state")

        limiter = t.planes.get(r["origen"])
        if limiter:
            txt(n, "dnpipe", limiter)    # dummynet (filter.inc:3636)

        s = ET.SubElement(n, "source")
        if r["origen"] == "any":
            vacio(s, "any")
        else:
            txt(s, "address", r["origen"])

        d = ET.SubElement(n, "destination")
        if r["destino"] == "any":
            vacio(d, "any")
        else:
            txt(d, "network", r["destino"])
            if r["puerto_destino"] is not None:
                txt(d, "port", str(r["puerto_destino"]))


def poner_snmp(raiz: ET.Element, t: Tablas) -> None:
    """SNMP v2c escuchando en la interfaz de gestion.

    OJO (bug real, verificado en up.inc:4039-4043):
        pfSense decide donde abre UDP/161 con $config['snmpd']['bindip'],
        que guarda el NOMBRE LOGICO de la interfaz ("lan"), no una IP.
        Sin ese campo, bsnmpd arranca y aparece en pgrep, pero solo abre el
        socket local /var/run/snmpd.sock (begemotSnmpdLocalPortStatus en
        /var/etc/snmpd.conf) y nunca crea begemotSnmpdPortStatus.<ip>.161.
        Sintoma: Zabbix recibe "cannot retrieve OID ... timed out" y los
        cientos de items de interfaz se quedan sin dato aunque existan.
    """
    sn = limpiar(raiz, "snmpd")
    txt(sn, "syslocation", "SierraNet Culiacan")
    txt(sn, "syscontact", "Operaciones SierraNet")
    txt(sn, "rocommunity", t.snmp)
    txt(sn, "bindip", t.snmp_bindip)
    vacio(sn, "enable")


def poner_nat(raiz: ET.Element) -> None:
    nat = raiz.find("nat")
    if nat is None:
        nat = ET.SubElement(raiz, "nat")
    out = nat.find("outbound")
    if out is None:
        out = ET.SubElement(nat, "outbound")
    modo = out.find("mode")
    if modo is None:
        modo = ET.SubElement(out, "mode")
    modo.text = "automatic"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def construir(base: str, password_hash: str, t: Tablas) -> str:
    arbol = ET.parse(base)
    raiz = arbol.getroot()
    if raiz.tag != "pfsense":
        raise SystemExit(f"{base} no es un config.xml de pfSense (raiz <{raiz.tag}>)")

    poner_system(raiz, password_hash, t)
    poner_interfaces(raiz, t)
    poner_vlans(raiz, t)
    poner_gateways(raiz, t)
    poner_dhcpd(raiz, t)
    poner_limiters(raiz, t)
    poner_reglas(raiz, t)
    poner_snmp(raiz, t)
    poner_nat(raiz)

    ET.indent(arbol, space="  ")
    return '<?xml version="1.0"?>\n' + ET.tostring(raiz, encoding="unicode") + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="config default real de pfSense")
    ap.add_argument("--out", required=True)
    ap.add_argument("--password",
                    help="contrasena de admin; si se omite, la de esquema.json")
    a = ap.parse_args()

    try:
        import bcrypt
    except ImportError:
        print("falta bcrypt: pip install bcrypt", file=sys.stderr)
        return 2

    esq = cargar()
    t = construir_tablas(esq)

    password = a.password or next(
        c["contrasena"] for c in esq["credenciales"]
        if c["sistema"].startswith("pfSense WebGUI"))
    h = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()
    xml = construir(a.base, h, t)

    try:
        ET.fromstring(xml)
    except ET.ParseError as e:
        print(f"XML INVALIDO: {e}", file=sys.stderr)
        return 1

    # write_bytes para no meter CRLF en Windows (la comparacion es por bytes).
    with open(a.out, "wb") as f:
        f.write(xml.encode("utf-8"))

    n_bloqueos = sum(1 for r in t.reglas if r["accion"] == "block")
    n_limit = sum(1 for r in t.reglas if t.planes.get(r["origen"]))
    n_pases = sum(1 for r in t.reglas
                  if r["accion"] == "pass" and not t.planes.get(r["origen"]))

    print(f"config.xml generado: {a.out} ({len(xml)} bytes)")
    print(f"  base        : {a.base}")
    print(f"  usuario     : {t.admin_usuario}")
    print(f"  interface   : {len(t.wans)} WAN + lan + {len(t.vlans)} VLAN")
    print(f"  reservas    : {len(t.reservas)}")
    print(f"  limiters    : {len(t.limiters)} (dnshaper)")
    print(f"  reglas      : {n_bloqueos} bloqueos + {n_limit} limit + {n_pases} pases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
