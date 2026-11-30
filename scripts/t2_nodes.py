"""T2 (parte 2) — Ajuste de nodos: VPCS de negocio y reduccion de recursos.

QUE HACE
  1. Recrea C-N01 y C-N02 como VPCS (hoy son QEMU Alpine de 128 MB).
     El disco de esos QEMU es un clon enlazado de la imagen cloud-init: no
     contiene estado propio que perder.
  2. Baja PFSENSE de 24 a 9 adaptadores (solo se usan em2, em3, em4, em7 y
     em8; el resto eran los bridges de la v1) y su RAM de 1024 a 768 MB.
  3. Baja SRV-NMS a 2048 MB y SRV-SERVICIOS a 1024 MB.

  Los VPCS de negocio quedan con su `startup.vpc`:
      set pcname C-N01
      ip 10.10.20.101 10.10.20.1 24

POR QUE 9 ADAPTADORES Y NO 8
  El numero de adaptador coincide con el de la interfaz: adapter 8 = em8, el
  tronco 802.1Q. Con 8 adaptadores (0..7) em8 no existiria y el tronco
  desapareceria. 9 adaptadores (0..8) es el minimo que conserva la topologia.

USO
  python -I scripts\\t2_nodes.py --check
  python -I scripts\\t2_nodes.py --apply
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3080/v2"
PROJECT_NAME = "SierraNet-ISP"
PROJECTS_DIR = pathlib.Path(r"D:\SierraNet-ISP\gns3\projects")

# nombre -> (nodo_id del viejo, ip, gw, mascara, puerto del switch)
NEGOCIO = {
    "C-N01": ("10.10.20.101", "10.10.20.1", 24, 11),
    "C-N02": ("10.10.20.102", "10.10.20.1", 24, 12),
}

RECURSOS = {
    "PFSENSE": {"ram": 768, "adapters": 9},
    "SRV-NMS": {"ram": 2048},
    "SRV-SERVICIOS": {"ram": 1024},
}


def api(method: str, path: str, payload: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode()[:300]}")


def project() -> dict:
    for p in api("GET", "/projects"):
        if p["name"] == PROJECT_NAME:
            return p
    raise SystemExit(f"no existe el proyecto {PROJECT_NAME}")


def nodes(pid: str) -> list[dict]:
    return api("GET", f"/projects/{pid}/nodes")


def check(pid: str) -> list[str]:
    """Devuelve la lista de cambios pendientes, sin tocar nada."""
    pend = []
    por_nombre = {n["name"]: n for n in nodes(pid)}
    for nombre, (ip, gw, mask, _p) in NEGOCIO.items():
        n = por_nombre.get(nombre)
        if n is None:
            pend.append(f"{nombre}: no existe")
        elif n["node_type"] != "vpcs":
            pend.append(f"{nombre}: es {n['node_type']}, debe ser vpcs")
    for nombre, props in RECURSOS.items():
        n = por_nombre.get(nombre)
        if n is None:
            pend.append(f"{nombre}: no existe")
            continue
        for k, v in props.items():
            actual = n.get("properties", {}).get(k)
            if actual != v:
                pend.append(f"{nombre}: {k} {actual} -> {v}")
    return pend


def crear_vpcs(pid: str, nombre: str, viejo: dict | None) -> None:
    x = viejo["x"] if viejo else 0
    y = viejo["y"] if viejo else 0
    api("POST", f"/projects/{pid}/nodes", {
        "name": nombre, "node_type": "vpcs", "compute_id": "local",
        "x": x, "y": y,
    })


def escribir_startup(pid: str, nombre: str, ip: str, gw: str, mask: int) -> pathlib.Path:
    """Escribe el startup.vpc del nodo VPCS."""
    n = next(n for n in nodes(pid) if n["name"] == nombre)
    d = PROJECTS_DIR / pid / "project-files" / "vpcs" / n["node_id"]
    d.mkdir(parents=True, exist_ok=True)
    f = d / "startup.vpc"
    f.write_text(f"set pcname {nombre}\nip {ip} {gw} {mask}\n", encoding="utf-8")
    return f


def enlazar(pid: str, switch_id: str, puerto: int, node_id: str) -> None:
    api("POST", f"/projects/{pid}/links", {"nodes": [
        {"node_id": switch_id, "adapter_number": 0, "port_number": puerto},
        {"node_id": node_id, "adapter_number": 0, "port_number": 0},
    ]})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not (args.check or args.apply):
        ap.print_help()
        return 2

    p = project()
    pid = p["project_id"]

    pend = check(pid)
    if not pend:
        print("nada que hacer: los nodos ya cumplen la especificacion")
        return 0
    print(f"cambios pendientes ({len(pend)}):")
    for x in pend:
        print(f"  {x}")
    if not args.apply:
        return 0

    if p["status"] != "opened":
        api("POST", f"/projects/{pid}/open")

    por_nombre = {n["name"]: n for n in nodes(pid)}
    switch_id = por_nombre["SW-CORE"]["node_id"]

    # 1. VPCS de negocio
    for nombre, (ip, gw, mask, puerto) in NEGOCIO.items():
        n = por_nombre.get(nombre)
        if n is not None and n["node_type"] == "vpcs":
            continue
        # Desconectar y eliminar los enlaces que toquen al nodo viejo
        if n is not None:
            for l in api("GET", f"/projects/{pid}/links"):
                if any(x["node_id"] == n["node_id"] for x in l["nodes"]):
                    api("DELETE", f"/projects/{pid}/links/{l['link_id']}")
            api("DELETE", f"/projects/{pid}/nodes/{n['node_id']}")
            print(f"  {nombre}: QEMU eliminado")
        crear_vpcs(pid, nombre, n)
        nuevo = next(x for x in nodes(pid) if x["name"] == nombre)
        f = escribir_startup(pid, nombre, ip, gw, mask)
        print(f"  {nombre}: VPCS creado, {f.name} -> {ip}/{mask} gw {gw}")
        enlazar(pid, switch_id, puerto, nuevo["node_id"])
        print(f"  {nombre}: enlazado al switch p{puerto}")

    # 2. Recursos (con el proyecto abierto, PARAR el nodo antes de cambiar RAM)
    for nombre, props in RECURSOS.items():
        n = next(x for x in nodes(pid) if x["name"] == nombre)
        if n["status"] == "started":
            api("POST", f"/projects/{pid}/nodes/{n['node_id']}/stop")
            print(f"  {nombre}: detenido para cambiar recursos")
        api("PUT", f"/projects/{pid}/nodes/{n['node_id']}",
            {"properties": props})
        print(f"  {nombre}: {props}")

    print("\nhecho. Verificar con: python -I scripts\\t2_nodes.py --check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
