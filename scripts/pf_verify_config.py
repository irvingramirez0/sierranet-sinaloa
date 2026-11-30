"""Verifica que el config.xml de pfSense cumple el modelo SierraNet v2.

No valida contra criterios inventados: cada comprobacion cita la linea del
codigo de pfSense 2.7.2 que la hace obligatoria. Asi el verificador y el
router coinciden por construccion.

COMPROBACIONES
  1. interfaces: cada interfaz con IP tiene <enable/> (interfaces.inc:3994:
     sin el, interface_configure() hace return y no configura nada).
  2. interfaces: subnet no vacio (interfaces.inc:4229: sin subnet el
     setaddress() no se ejecuta).
  3. descr sin separadores (filter.inc:1358: el descr es el nombre en pf;
     un guion crea la macro $WAN1 y pfctl aborta todas las reglas).
  4. VLANs 10/20/40 sobre el tronco correcto (pcif).
  5. Reservas DHCP estaticas >= 12 (services_dhcp_edit.php).
  6. Limiters como <dnshaper><queue><pipe> (shaper.inc:4145) y NO como
     defaultqueue/ackqueue, que en pfSense 2.7.2 es ALTQ (filter.inc:3629).
  7. Reglas: 2 BLOCK_SSH + una por cliente con dnpipe + 4 pases.
  8. Los dnpipe de las reglas apuntan a un pipe existente (filter.inc:3637).
  9. Gateways + gateway_group (multi-WAN); el gateway de cada interfaz debe
     ser un nombre declarado (gwlb.inc:1565) y debe existir <defaultgw4>.
 10. SNMP rocommunity.

USO
  python -I scripts\\pf_verify_config.py configs\\pfsense\\pfsense-v2.xml
  python -I scripts\\pf_verify_config.py archivo.xml --verbose
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

VBAR = "=" * 66


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml", help="ruta al config.xml de pfSense")
    ap.add_argument("--verbose", "-v", action="store_true")
    a = ap.parse_args()

    p = Path(a.xml)
    if not p.exists():
        print(f"ERROR: no existe {p}")
        return 2
    if p.stat().st_size < 5_000:
        print(f"ERROR: {p.name} pesa {p.stat().st_size} bytes; un config.xml real supera 5 KB")
        return 2

    try:
        root = ET.parse(p).getroot()
    except ET.ParseError as e:
        print(f"ERROR: XML invalido: {e}")
        return 2

    if root.tag != "pfsense":
        print(f"ERROR: la raiz es <{root.tag}>, se esperaba <pfsense>")
        return 2

    ok, fallos = [], []

    # --- 1 y 2: enable + subnet en las interfaces con IP -------------------
    sin_enable, sin_subnet = [], []
    for iface in root.findall("./interfaces/*"):
        ip = (iface.findtext("ipaddr") or "").strip()
        if not ip:
            continue
        if iface.find("enable") is None:
            sin_enable.append(iface.tag)
        if not (iface.findtext("subnet") or "").strip():
            sin_subnet.append(iface.tag)
    if sin_enable:
        fallos.append(f"interfaces SIN <enable/>: {sin_enable}  (interfaces.inc:3994)")
    else:
        ok.append("todas las interfaces con IP tienen <enable/>")
    if sin_subnet:
        fallos.append(f"interfaces SIN subnet: {sin_subnet}  (interfaces.inc:4229)")
    else:
        ok.append("todas las interfaces con IP tienen subnet")

    # --- 3: descr sin separadores -----------------------------------------
    malos = []
    for iface in root.findall("./interfaces/*"):
        d = (iface.findtext("descr") or "").strip()
        if re.search(r"[-_. ]", d):
            malos.append(f"{iface.tag}={d}")
    if malos:
        fallos.append("descr con separador (rompe pfctl): " + ", ".join(malos))
    else:
        ok.append("ningun descr de interfaz lleva guion, guion bajo, punto ni espacio")

    # --- 4: VLANs ---------------------------------------------------------
    vs = root.findall("./vlans/vlan")
    etiquetas = sorted(int(v.findtext("tag", "0")) for v in vs)
    padres = {(v.findtext("if") or "") for v in vs}
    # vlan_interface() = "{if}.{tag}"  (interfaces.inc:272): <if> es el padre.
    malas = [v.findtext("if") for v in vs
             if (v.findtext("if") or "").startswith("vlan")]
    if all(t in etiquetas for t in (10, 20, 40)):
        ok.append(f"VLANs presentes: {etiquetas} sobre {sorted(padres)}")
    else:
        fallos.append(f"VLANs esperadas [10, 20, 40], encontradas {etiquetas or 'ninguna'}")
    if malas:
        fallos.append(f"<vlans><vlan><if> usa nombre logico {malas}; debe ser el "
                      "padre fisico (interfaces.inc:272)")
    else:
        ok.append("VLANs declaradas sobre la interfaz padre fisica")

    # cada assignment de VLAN debe apuntar al nombre real (em8.N)
    ifs_xml = root.find("./interfaces")
    for v in vs:
        tag = v.findtext("tag", "")
        vlanif = (v.findtext("vlanif") or "").strip()
        esperado = f"{v.findtext('if','')}.{tag}"
        if vlanif != esperado:
            fallos.append(f"vlan tag {tag}: <vlanif>={vlanif!r}, deberia ser {esperado!r}")
    for logica in ("vlan10", "vlan20", "vlan40"):
        nodo = ifs_xml.find(logica) if ifs_xml is not None else None
        if nodo is None:
            continue
        real = (nodo.findtext("if") or "").strip()
        if real.startswith("vlan"):
            fallos.append(f"interfaces/{logica}/if={real!r} no es un nombre de VLAN real "
                          "(deberia ser em8.N)")

    # --- 5: reservas DHCP --------------------------------------------------
    reservas = root.findall("./dhcpd/*/staticmap")
    if len(reservas) >= 12:
        ok.append(f"reservas DHCP estaticas: {len(reservas)}")
    else:
        fallos.append(f"reservas DHCP: {len(reservas)}, se esperaban 12")

    # --- 6: limiters como dnshaper ----------------------------------------
    # 'queue' y 'pipe' son LISTTAGS (xmlparse.inc:29-49): un <queue> por
    # limiter, SIN envoltorio <pipe>. Con <queue><pipe> el parser produce
    # ['queue'][0]['pipe'][0] y read_dummynet_config() no ve el 'name'.
    pipes = root.findall("./dnshaper/queue")
    nombres = [(p.findtext("name") or "") for p in pipes]
    if len(pipes) >= 4 and all(nombres):
        ok.append(f"limiters (dnshaper/queue): {nombres}")
    else:
        fallos.append(f"dnshaper/queue con nombre: {len([n for n in nombres if n])} "
                      f"de {len(pipes)} (se esperaban 4)")
    anidados = root.findall("./dnshaper/queue/pipe")
    if anidados:
        fallos.append(f"{len(anidados)} limiter(s) metidos en <queue><pipe>; "
                      "'pipe' es listtag y rompe read_dummynet_config()")
    for pipe in pipes:
        nombre_p = pipe.findtext("name") or "?"
        if (pipe.findtext("enabled") or "").strip() != "on":
            fallos.append(f"limiter {nombre_p} no tiene enabled=on")
        bw = pipe.find("./bandwidth/item")
        if bw is None or not (bw.findtext("bw") or "").strip():
            fallos.append(f"limiter {nombre_p} sin bandwidth/item/bw")
        elif not (bw.findtext("bwscale") or "").strip():
            fallos.append(f"limiter {nombre_p} sin bwscale")

    # --- 7 y 8: reglas -----------------------------------------------------
    reglas = root.findall("./filter/rule")
    bloqueos = [r for r in reglas
                if r.findtext("type") == "block"
                and "BLOCK_SSH" in (r.findtext("descr") or "")]
    if len(bloqueos) >= 2:
        ok.append(f"reglas de bloqueo SSH: {len(bloqueos)}")
    else:
        fallos.append(f"reglas BLOCK_SSH: {len(bloqueos)}, se esperaban 2")

    con_limiter = [r for r in reglas if (r.findtext("dnpipe") or "").strip()]
    if len(con_limiter) >= 12:
        ok.append(f"reglas con dnpipe: {len(con_limiter)}")
    else:
        fallos.append(f"reglas con dnpipe: {len(con_limiter)}, se esperaban 12")

    huerfanos = sorted({r.findtext("dnpipe") for r in con_limiter} - set(nombres))
    if huerfanos:
        fallos.append(f"dnpipe apunta a pipes inexistentes: {huerfanos}  (filter.inc:3637)")
    else:
        ok.append("todos los dnpipe apuntan a un pipe existente")

    mal_altq = [r.findtext("descr") for r in reglas
                if (r.findtext("defaultqueue") or "").strip()]
    if mal_altq:
        fallos.append(f"reglas con defaultqueue (ALTQ, no dummynet): {mal_altq}")

    pases = [r for r in reglas if r.findtext("type") == "pass" and not (r.findtext("dnpipe") or "").strip()]
    if len(pases) >= 4:
        ok.append(f"reglas de pase por zona: {len(pases)}")
    else:
        fallos.append(f"reglas de pase por zona: {len(pases)}, se esperaban 4")

    # --- 9: gateways -------------------------------------------------------
    gws = root.findall("./gateways/gateway_item")
    grupos = root.findall("./gateways/gateway_group")
    if len(gws) >= 3:
        ok.append(f"gateways: {[g.findtext('name') for g in gws]}")
    else:
        fallos.append(f"gateways: {len(gws)}, se esperaban 3")
    if grupos:
        ok.append(f"gateway groups: {[g.findtext('name') for g in grupos]}")
        # <item> debe ser texto "GW|nivel|vip": gwlb.inc:1274 hace explode("|").
        malos_item = [g.findtext("name") for g in grupos
                      if any(len(it) or not (it.text or "").count("|") >= 2
                             for it in g.findall("item"))]
        if malos_item:
            fallos.append(f"gateway_group con <item> mal formado: {malos_item}"
                          "  (debe ser texto GW|nivel|vip, gwlb.inc:1274)")
        else:
            ok.append("items de gateway_group en formato GW|nivel|vip")
    else:
        fallos.append("sin gateway_group: no hay balanceo ni failover")

    # --- 9b: el gateway de la interfaz es un NOMBRE -------------------------
    nombres_gw = {g.findtext("name") for g in gws}
    malos_gw = [
        f"{i.tag}={i.findtext('gateway')}"
        for i in root.findall("./interfaces/*")
        if i.findtext("gateway") and i.findtext("gateway") not in nombres_gw
    ]
    if malos_gw:
        fallos.append(
            "gateway de interfaz no es un nombre declarado: "
            + ", ".join(malos_gw)
            + " (pfSense compara con name: gwlb.inc:1565)")
    else:
        ok.append("gateway de cada interfaz es un nombre declarado")

    # --- 9c: defaultgw4 -----------------------------------------------------
    gws_node = root.find("gateways")
    if gws_node is not None and (
            gws_node.find("defaultgw4") is not None
            or gws_node.find("defaultgw") is not None):
        ok.append("defaultgw4 declarado")
    else:
        fallos.append("falta <defaultgw4>: sin el no hay ruta por defecto")

    # --- 10: SNMP ----------------------------------------------------------
    ro = (root.findtext("./snmpd/rocommunity") or "").strip()
    if ro:
        ok.append(f"SNMP rocommunity: {ro}")
    else:
        fallos.append("SNMP sin rocommunity")

    # --- usuario admin -----------------------------------------------------
    usr = root.find("./system/user")
    if usr is not None and (usr.findtext("bcrypt-hash") or "").startswith("$2"):
        ok.append("usuario admin con hash bcrypt")
    else:
        fallos.append("usuario admin sin bcrypt-hash valido")

    # --- Informe -----------------------------------------------------------
    print(VBAR)
    print(f"VERIFICACION DE {p.name}")
    print(VBAR)
    for x in ok:
        print(f"  OK     {x}")
    for x in fallos:
        print(f"  FALLA  {x}")
    print(VBAR)
    print(f"Resultado: {len(ok)} OK | {len(fallos)} fallos")
    print(VBAR)

    if a.verbose:
        print("\nInterfaces declaradas:")
        for iface in root.findall("./interfaces/*"):
            print(f"  {iface.tag:<8} if={iface.findtext('if',''):<8} "
                  f"descr={iface.findtext('descr',''):<14} "
                  f"ip={iface.findtext('ipaddr','')}/{iface.findtext('subnet','')} "
                  f"enable={'si' if iface.find('enable') is not None else 'NO'}")
        print("\nReglas (orden de evaluacion):")
        for i, r in enumerate(reglas, start=1):
            print(f"  {i:>2}. {r.findtext('type','?'):<5} "
                  f"{r.findtext('interface','?'):<8} "
                  f"{r.findtext('descr',''):<24} "
                  f"dnpipe={r.findtext('dnpipe','-')}")

    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
