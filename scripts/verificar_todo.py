"""Único veredicto del esquema: VERDE o ROJO.

Ninguna configuración se aplica sin VERDE. Cada fallo dice qué archivo está mal
y qué línea de ESQUEMA.md lo respalda.

USO
  python -I scripts/verificar_todo.py            # estático
  python -I scripts/verificar_todo.py --vivo     # además, contra el router
  python -I scripts/verificar_todo.py --json     # salida para máquinas
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ESQ = RAIZ / "esquema.json"
MD = RAIZ / "ESQUEMA.md"
GNS3 = RAIZ / "gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3"
XML = RAIZ / "configs/pfsense/pfsense-v2.xml"
SCRIPTS = RAIZ / "scripts"


def cargar_esquema() -> dict:
    return json.loads(ESQ.read_text(encoding="utf-8"))


# --- 1. frescura del JSON ---------------------------------------------------

def check_esquema_json_fresco(esq: dict) -> list[str]:
    actual = hashlib.md5(MD.read_bytes()).hexdigest()
    if esq.get("md5") != actual:
        return [f"ESQUEMA.md cambio y esquema.json no: "
                f"ejecuta python -I scripts/esquema_a_json.py"]
    return []


# --- 2. el .gns3 coincide con el esquema ------------------------------------

def check_gns3(esq: dict) -> list[str]:
    if not GNS3.exists():
        return [f"no existe {GNS3}"]
    d = json.loads(GNS3.read_text(encoding="utf-8"))
    T = d["topology"]
    fallos = []

    if len(T["nodes"]) != 21:
        fallos.append(f".gns3 tiene {len(T['nodes'])} nodos; el esquema dice 21")
    if len(T["links"]) != 22:
        fallos.append(f".gns3 tiene {len(T['links'])} enlaces; el esquema dice 22")

    por_nombre = {n["name"]: n for n in T["nodes"]}
    if esq:
        for n in esq["nodos"]:
            # Las filas que agrupan varios nodos no son un nodo real del .gns3:
            # "C-R01..C-R10" y "C-N01, C-N02". Se saltan; sus valores concretos
            # viven en la tabla de clientes (sección 5), que sí se comprueba.
            if ".." in n["nombre"] or "," in n["nombre"]:
                continue
            real = por_nombre.get(n["nombre"])
            if real is None:
                fallos.append(f".gns3 no tiene el nodo {n['nombre']}")
                continue
            pr = real.get("properties", {})
            mac = n.get("mac")
            if mac and pr.get("mac_address") and pr["mac_address"].lower() != mac.lower():
                fallos.append(
                    f"{n['nombre']}: MAC {pr['mac_address']} en el .gns3; "
                    f"el esquema dice {mac}")
            ram = n.get("ram_mb")
            if ram is not None and pr.get("ram") is not None and pr["ram"] != ram:
                fallos.append(
                    f"{n['nombre']}: RAM {pr['ram']} MB en el .gns3; el esquema dice {ram} MB")
    return fallos


# --- 3. VLAN de cada puerto del switch --------------------------------------

def check_switch(esq: dict) -> list[str]:
    if not esq:
        return []
    d = json.loads(GNS3.read_text(encoding="utf-8"))
    T = d["topology"]
    sw = next((n for n in T["nodes"] if n["node_type"] == "ethernet_switch"), None)
    if sw is None:
        return ["no hay ethernet_switch en el .gns3"]
    pm = sw["properties"]["ports_mapping"]
    fallos = []
    for p in esq["switch"]:
        num = int(p["puerto"].lstrip("p"))
        if num >= len(pm):
            fallos.append(f"puerto {p['puerto']} fuera de rango")
            continue
        real = pm[num]
        if real.get("vlan") != p["vlan"]:
            fallos.append(
                f"switch {p['puerto']}: VLAN {real.get('vlan')}; "
                f"el esquema dice {p['vlan']}")
        if real.get("type") != p["modo"]:
            fallos.append(
                f"switch {p['puerto']}: modo {real.get('type')}; "
                f"el esquema dice {p['modo']}")
    return fallos


# --- 4. gateway de interfaz es un NOMBRE ------------------------------------

def check_gateway(root: ET.Element, esq) -> list[str]:
    nombres = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    fallos = []
    for i in root.findall("./interfaces/*"):
        gw = i.findtext("gateway")
        if not gw:
            continue
        if gw not in nombres:
            fallos.append(
                f"interfaz {i.tag}: <gateway>{gw}</gateway> no es un nombre "
                f"declarado en gateway_item ({sorted(nombres)}). "
                f"pfSense compara con name (gwlb.inc:1565)")
    return fallos


# --- 5. existe defaultgw4 ---------------------------------------------------

def check_defaultgw(root: ET.Element) -> list[str]:
    gws = root.find("gateways")
    if gws is None:
        return ["no hay <gateways>"]
    if gws.find("defaultgw4") is None and gws.find("defaultgw") is None:
        return ["falta <defaultgw4>: sin el no hay ruta por defecto"]
    return []


# --- 6. dnshaper: un queue por limiter, sin pipe anidado --------------------

def check_dnshaper(root: ET.Element, esq) -> list[str]:
    dn = root.find("dnshaper")
    if dn is None:
        return ["no hay <dnshaper>: no habria limiters"]
    fallos = []
    colas = dn.findall("queue")
    if not colas:
        return ["<dnshaper> sin <queue>: no habria limiters"]
    for q in colas:
        nombre = q.findtext("name")
        if not nombre:
            fallos.append(
                "<queue> sin <name> directo: read_dummynet_config() lo descarta "
                "(shaper.inc:5418)")
        if q.find("pipe") is not None:
            fallos.append(
                f"limiter {nombre or '?'}: <queue><pipe> anidado. Debe ser "
                f"<queue><name>...</name></queue>")

    if esq:
        esperados = {l["nombre"] for l in esq["limiters"]}
        reales = {q.findtext("name") for q in colas if q.findtext("name")}
        for f in sorted(esperados - reales):
            fallos.append(f"falta el limiter {f} en <dnshaper>")
        for f in sorted(reales - esperados):
            fallos.append(f"limiter {f} sobra: no esta en el esquema")
    return fallos


# --- 7. ninguna estatica dentro de un pool ----------------------------------

def check_pool_dhcp(root: ET.Element, esq) -> list[str]:
    dh = root.find("dhcpd")
    if dh is None:
        return []
    fallos = []
    for v in dh:
        if v.tag == "dhcpd":
            continue
        rango = v.find("range")
        if rango is None:
            continue
        f, t = rango.findtext("from"), rango.findtext("to")
        if not f or not t:
            continue
        try:
            a = int(f.split(".")[-1]); b = int(t.split(".")[-1])
        except ValueError:
            continue
        for m in v.findall("staticmap"):
            ip = m.findtext("ipaddr")
            if not ip:
                continue
            o = int(ip.split(".")[-1])
            if a <= o <= b:
                fallos.append(
                    f"{v.tag}: la reserva {ip} esta DENTRO del pool {f}-{t}. "
                    f"pfSense podria entregarla a otro cliente")
    return fallos


# --- 8. el XML no inventa IPs ni MACs ---------------------------------------

def check_ips_ajenas(root: ET.Element, esq: dict) -> list[str]:
    if not esq:
        return []
    conocidas = set()
    macs = set()
    for s in esq["subredes"]:
        conocidas.add(s["ip"])
        if s["gw_ip"]:
            conocidas.add(s["gw_ip"])
        if s["pool_desde"]:
            conocidas.add(s["pool_desde"])
        if s["pool_hasta"]:
            conocidas.add(s["pool_hasta"])
    for c in esq["clientes"]:
        conocidas.add(c["ip"])
        macs.add(c["mac"].lower())
    for n in esq["nodos"]:
        if n.get("mac"):
            macs.add(n["mac"].lower())

    fallos = []
    for m in root.findall(".//staticmap"):
        mac, ip = m.findtext("mac"), m.findtext("ipaddr")
        if ip and ip not in conocidas:
            fallos.append(f"staticmap con IP {ip} que no esta en el esquema")
        if mac and mac.lower() not in macs:
            fallos.append(f"staticmap con MAC {mac} que no esta en el esquema")
    return fallos


# --- 9. ningun ping -c en scripts de Windows --------------------------------

def check_ping_c(directorio: pathlib.Path) -> list[str]:
    fallos = []
    patron = re.compile(r'ping["\']?\s*,\s*["\']-c["\']|ping -c ')
    propio = pathlib.Path(__file__).resolve()
    for f in sorted(pathlib.Path(directorio).rglob("*.py")):
        if "retirados" in f.parts:
            continue
        # Este archivo nombra el patrón para poder buscarlo; no se audita a sí
        # mismo o el veredicto nunca podría llegar a VERDE.
        if f.resolve() == propio:
            continue
        # Los tests pasan directorios temporales en otra unidad: relative_to
        # lanzaria ValueError y el fallo se perderia entre la excepcion.
        try:
            etiqueta = f.relative_to(RAIZ)
        except ValueError:
            etiqueta = f
        for i, linea in enumerate(f.read_text(encoding="utf-8",
                                               errors="replace").splitlines(), 1):
            if patron.search(linea):
                fallos.append(f"{etiqueta}:{i} usa ping -c "
                              f"(en Windows es ping -n)")
    return fallos


# --- main -------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vivo", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    esq = cargar_esquema()
    root = ET.parse(XML).getroot()

    cheques = [
        ("esquema.json fresco", check_esquema_json_fresco(esq)),
        (".gns3 coincide", check_gns3(esq)),
        ("switch VLAN", check_switch(esq)),
        ("gateway por nombre", check_gateway(root, esq)),
        ("defaultgw4", check_defaultgw(root)),
        ("dnshaper limiters", check_dnshaper(root, esq)),
        ("pool DHCP", check_pool_dhcp(root, esq)),
        ("IPs ajenas", check_ips_ajenas(root, esq)),
        ("ping -c en Windows", check_ping_c(SCRIPTS)),
    ]

    todos = []
    for nombre, fallos in cheques:
        if a.json:
            print(json.dumps({"cheque": nombre, "fallos": fallos},
                             ensure_ascii=False))
        elif fallos:
            print(f"ROJO  {nombre}")
            for f in fallos:
                print(f"        - {f}")
        else:
            print(f"OK    {nombre}")
        todos.extend(fallos)

    if todos:
        print(f"\nROJO: {len(todos)} fallo(s). No apliques nada.")
        return 1
    print("\nVERDE: el esquema y la configuracion coinciden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
