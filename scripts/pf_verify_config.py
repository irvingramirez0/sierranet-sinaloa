"""Verifica que un config.xml de pfSense corresponde al modelo SierraNet v2.

No basta con tener el archivo: hay que comprobar que lo que contiene es lo que
se implemento. Este script lee el XML y contrasta los elementos que el enunciado
exige y que historicamente se documentaron sin existir:

  - VLANs 10, 20, 40
  - 12 reservas DHCP estaticas
  - 4 limitadores dummynet
  - Reglas de firewall cargadas (> 100)
  - Regla de bloqueo de SSH desde las VLAN de clientes
  - Comunidad SNMP
  - Nombres de interfaz SIN guion (la causa del fallo de pfctl)

Uso:
  python -I scripts\\pf_verify_config.py Evidencias\\configuracion\\config-2026-11-29.xml
  python -I scripts\\pf_verify_config.py archivo.xml --verbose
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

VBAR = "=" * 62


def texto(elem, ruta, default=""):
    if elem is None:
        return default
    n = elem.find(ruta)
    return (n.text or default).strip() if n is not None else default


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml", help="ruta al config.xml de pfSense")
    ap.add_argument("--verbose", "-v", action="store_true")
    a = ap.parse_args()

    p = Path(a.xml)
    if not p.exists():
        print(f"ERROR: no existe {p}")
        return 2
    if p.stat().st_size < 10_000:
        print(f"ERROR: {p.name} pesa {p.stat().st_size} bytes; un config.xml real supera 50 KB")
        print("Probablemente la captura o la copia se interrumpio.")
        return 2

    try:
        root = ET.parse(p).getroot()
    except ET.ParseError as e:
        print(f"ERROR: XML invalido: {e}")
        return 2

    ok, fallos = [], []

    # --- 1. VLANs ---
    etiquetas = sorted(
        int(v.findtext("tag", "0")) for v in root.findall("./vlans/vlan"))
    esperadas = [10, 20, 40]
    if all(t in etiquetas for t in esperadas):
        ok.append(f"VLANs presentes: {etiquetas}")
    else:
        fallos.append(f"VLANs esperadas {esperadas}, encontradas {etiquetas or 'ninguna'}")

    # --- 2. Reservas DHCP ---
    reservas = root.findall("./dhcpd/*/staticmap")
    if len(reservas) >= 12:
        ok.append(f"reservas DHCP estaticas: {len(reservas)}")
    else:
        fallos.append(f"reservas DHCP: {len(reservas)}, se esperaban 12")

    # --- 3. Limitadores ---
    limiters = root.findall("./limiters/limiter")
    nombres = [lim.findtext("name", "") for lim in limiters]
    if len(limiters) >= 4:
        ok.append(f"limitadores: {nombres}")
    else:
        fallos.append(f"limitadores: {len(limiters)} ({nombres}), se esperaban 4")

    # --- 4. Reglas ---
    reglas = root.findall("./filter/rule")
    if len(reglas) >= 100:
        ok.append(f"reglas de firewall: {len(reglas)}")
    else:
        fallos.append(f"reglas: {len(reglas)}, se esperaban >100 (pfctl -sr | wc -l)")

    # --- 5. Bloqueo SSH desde VLAN de clientes ---
    bloqueos = [
        r for r in reglas
        if r.findtext("type") == "block"
        and "SSH_GESTION" in (r.findtext("descr") or "")
    ]
    if bloqueos:
        ok.append(f"reglas de bloqueo SSH: {len(bloqueos)}")
    else:
        fallos.append("no hay regla BLOCK_SSH_GESTION (requisito FCAPS S)")

    # --- 6. SNMP ---
    ro = texto(root, "./snmpd/rocommunity")
    if ro:
        ok.append(f"SNMP rocommunity: {ro}")
    else:
        fallos.append("SNMP sin rocommunity")

    # --- 7. Nombres de interfaz sin separadores ---
    malos = []
    for iface in root.findall("./interfaces/*"):
        d = iface.findtext("descr", "") or ""
        if re.search(r"[-_. ]", d):
            malos.append(f"{iface.tag}={d}")
    if malos:
        fallos.append("descr con separador (rompe pfctl): " + ", ".join(malos))
    else:
        ok.append("ningun descr de interfaz lleva guion, guion bajo, punto ni espacio")

    # --- 8. Gateways ---
    gws = root.findall("./gateways/gateway_item")
    grupos = root.findall("./gateways/gateway_group")
    if len(gws) >= 3:
        ok.append(f"gateways: {[g.findtext('name') for g in gws]}")
    else:
        fallos.append(f"gateways: {len(gws)}, se esperaban 3")
    if grupos:
        ok.append(f"gateway groups: {[g.findtext('name') for g in grupos]}")
    else:
        fallos.append("sin gateway_group: no hay balanceo ni failover")

    # --- Informe ---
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
                  f"descr={iface.findtext('descr',''):<16} "
                  f"ip={iface.findtext('ipaddr','')}")

    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
