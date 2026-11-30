"""T2 — Recableado del laboratorio a la topologia v2 (switch SW-CORE).

QUE HACE
  Reconstruye los enlaces del proyecto GNS3 para que los 12 clientes y
  SRV-SERVICIOS cuelguen del switch SW-CORE en lugar de pfSense, y deja un
  unico tronco 802.1Q entre pfSense (em8) y el puerto 0 del switch.

  Mapa resultante (puerto del switch -> nodo):
      p0      tronco dot1q  -> PFSENSE em8
      p1..p10 access VLAN10 -> C-R01 .. C-R10
      p11     access VLAN20 -> C-N01
      p12     access VLAN20 -> C-N02
      p13     access VLAN40 -> SRV-SERVICIOS (adaptador 1)
      p14..p23 reserva

  Se conservan sin tocar:
      PFSENSE em2/em3/em4 <-> ISP-A/B/C
      ISP-* <-> NAT-OUT
      PFSENSE em7 <-> SRV-NMS          (puerto dedicado, fuera del switch)
      SRV-SERVICIOS adaptador 0 <-> MGMT-HOST

SEGURIDAD
  Es idempotente: antes de crear cada enlace comprueba si ya existe con el
  mismo par de extremos. No borra enlaces que no gestione (WAN, ISPs, NMS).

USO
  python -I scripts\\t2_rewire.py --check     # solo muestra el plan
  python -I scripts\\t2_rewire.py --apply
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3080/v2"
PROJECT_NAME = "SierraNet-ISP"

# (nodo, adaptador, puerto) <-> (nodo, adaptador, puerto)
TRONCO = ("PFSENSE", 8, 0), ("SW-CORE", 0, 0)

ACCESO = [
    (("SW-CORE", 0, 1), ("C-R01", 0, 0)),
    (("SW-CORE", 0, 2), ("C-R02", 0, 0)),
    (("SW-CORE", 0, 3), ("C-R03", 0, 0)),
    (("SW-CORE", 0, 4), ("C-R04", 0, 0)),
    (("SW-CORE", 0, 5), ("C-R05", 0, 0)),
    (("SW-CORE", 0, 6), ("C-R06", 0, 0)),
    (("SW-CORE", 0, 7), ("C-R07", 0, 0)),
    (("SW-CORE", 0, 8), ("C-R08", 0, 0)),
    (("SW-CORE", 0, 9), ("C-R09", 0, 0)),
    (("SW-CORE", 0, 10), ("C-R10", 0, 0)),
    (("SW-CORE", 0, 11), ("C-N01", 0, 0)),
    (("SW-CORE", 0, 12), ("C-N02", 0, 0)),
    (("SW-CORE", 0, 13), ("SRV-SERVICIOS", 1, 0)),
]

# Enlaces que deben existir y NO se tocan (se verifican, no se recrean)
INTOCABLES = [
    (("SRV-SERVICIOS", 0, 0), ("MGMT-HOST", 0, 1)),
    (("PFSENSE", 7, 0), ("SRV-NMS", 0, 0)),
    (("PFSENSE", 2, 0), ("ISP-A", 0, 0)),
    (("PFSENSE", 3, 0), ("ISP-B", 0, 0)),
    (("PFSENSE", 4, 0), ("ISP-C", 0, 0)),
]


def api(method: str, path: str, payload: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode()[:300]}")


def project_id() -> str:
    for p in api("GET", "/projects"):
        if p["name"] == PROJECT_NAME:
            return p["project_id"]
    raise SystemExit(f"no existe el proyecto {PROJECT_NAME}")


def node_ids(pid: str) -> dict[str, str]:
    return {n["name"]: n["node_id"] for n in api("GET", f"/projects/{pid}/nodes")}


def existing_links(pid: str) -> list[dict]:
    return api("GET", f"/projects/{pid}/links")


def extrema(link: dict, ids: dict) -> tuple:
    """Normaliza los dos extremos de un enlace a ((nombre,adapter,port), ...)."""
    inv = {v: k for k, v in ids.items()}
    out = []
    for n in link["nodes"]:
        out.append((inv.get(n["node_id"], "?"), n["adapter_number"], n["port_number"]))
    return tuple(sorted(out))


def plan(ids: dict, links: list[dict], extra: list[tuple]) -> list[dict]:
    """Devuelve las acciones necesarias para dejar la topologia objetivo."""
    tiene = {extrema(l, ids) for l in links}
    acciones: list[dict] = []

    queremos = [TRONCO] + ACCESO + INTOCABLES
    for par in queremos:
        clave = tuple(sorted(par))
        if clave not in tiene:
            acciones.append({"accion": "crear", "par": par})

    # Enlaces a eliminar: cualquier enlace de un cliente o de SRV-SERVICIOS que
    # NO este en la lista de queridos. Se calcula sobre la topologia actual.
    gestionados = {"C-R01", "C-R02", "C-R03", "C-R04", "C-R05", "C-R06",
                   "C-R07", "C-R08", "C-R09", "C-R10", "C-N01", "C-N02",
                   "SRV-SERVICIOS"}
    conservar = {tuple(sorted(p)) for p in queremos}
    for l in links:
        clave = extrema(l, ids)
        if clave in conservar:
            continue
        nombres = {clave[0][0], clave[1][0]}
        if nombres & gestionados:
            acciones.append({"accion": "borrar", "link": l["link_id"], "par": clave})
    return acciones


def aplicar(pid: str, ids: dict, acciones: list[dict]) -> None:
    for a in acciones:
        if a["accion"] == "borrar":
            api("DELETE", f"/projects/{pid}/links/{a['link']}")
            print(f"  borrado  {a['par'][0][0]} <-> {a['par'][1][0]}")
        else:
            (n1, ad1, p1), (n2, ad2, p2) = a["par"]
            api("POST", f"/projects/{pid}/links", {"nodes": [
                {"node_id": ids[n1], "adapter_number": ad1, "port_number": p1},
                {"node_id": ids[n2], "adapter_number": ad2, "port_number": p2},
            ]})
            print(f"  creado   {n1}[a{ad1},p{p1}] <-> {n2}[a{ad2},p{p2}]")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not (args.check or args.apply):
        ap.print_help()
        return 2

    pid = project_id()
    ids = node_ids(pid)
    links = existing_links(pid)

    faltan = [n for n in [x[0][0] for x in [TRONCO] + ACCESO] if n not in ids]
    if faltan:
        raise SystemExit(f"faltan nodos en el proyecto: {sorted(set(faltan))}")

    acciones = plan(ids, links, [])
    print(f"nodos={len(ids)} enlaces={len(links)} acciones={len(acciones)}")
    for a in acciones:
        if a["accion"] == "borrar":
            print(f"  BORRAR  {a['par'][0][0]} <-> {a['par'][1][0]}")
        else:
            (n1, ad1, p1), (n2, ad2, p2) = a["par"]
            print(f"  CREAR   {n1}[a{ad1},p{p1}] <-> {n2}[a{ad2},p{p2}]")

    # Verificacion de los intocables
    tiene = {extrema(l, ids) for l in links}
    for par in INTOCABLES:
        estado = "OK" if tuple(sorted(par)) in tiene else "FALTA"
        print(f"  intocable {par[0][0]} <-> {par[1][0]}: {estado}")

    if args.apply and acciones:
        aplicar(pid, ids, acciones)
        print("aplicado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
