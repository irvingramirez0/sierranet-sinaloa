"""Configura los 12 clientes del laboratorio (10 VPCS + 2 Alpine).

- VPCS (C-R01..C-R10): IP estática igual a su reserva DHCP documentada.
  Se configuran por la consola telnet de VPCS (comando `ip`).
- Alpine (C-N01, C-N02): DHCP real con reserva por MAC en pfSense.

Uso:
  python scripts\\clients.py --report          # tabla de asignaciones
  python scripts\\clients.py --apply           # aplica IPs a los VPCS vía consola
  python scripts\\clients.py --apply --dry-run # muestra comandos sin enviarlos
"""
import argparse
import csv
import json
import pathlib
import socket
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:3080/v2"
PROJECT = "SierraNet-ISP"
RESERVAS = pathlib.Path(r"D:\SierraNet-ISP\configs\clientes\reservas.csv")


def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode()
        return json.loads(body) if body else {}


def load_reservas() -> list[dict]:
    with RESERVAS.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def project_id() -> str:
    for p in api("GET", "/projects"):
        if p["name"] == PROJECT:
            return p["project_id"]
    raise SystemExit(f"no existe el proyecto {PROJECT}")


def node_by_name(pid: str, name: str) -> dict:
    for n in api("GET", f"/projects/{pid}/nodes"):
        if n["name"] == name:
            return n
    raise SystemExit(f"no existe el nodo {name}")


def vpcs_console(pid: str, node: dict) -> tuple[str, int]:
    """Devuelve (host, puerto) de la consola telnet de un nodo VPCS."""
    info = api("GET", f"/projects/{pid}/nodes/{node['node_id']}")
    console_host = info.get("console_host") or "127.0.0.1"
    console_port = info.get("console")
    if not console_port:
        raise SystemExit(f"el nodo {node['name']} no tiene consola asignada (¿proyecto abierto?)")
    return console_host, int(console_port)


def send_vpcs_command(host: str, port: int, commands: list[str], wait: float = 1.0) -> str:
    out = []
    with socket.create_connection((host, port), timeout=10) as s:
        s.settimeout(2)
        time.sleep(0.5)
        try:
            s.recv(4096)
        except socket.timeout:
            pass
        for cmd in commands:
            s.sendall((cmd + "\n").encode())
            time.sleep(wait)
            try:
                out.append(s.recv(8192).decode(errors="replace"))
            except socket.timeout:
                out.append("")
    return "".join(out)


def apply_vpcs(pid: str, row: dict, dry_run: bool) -> bool:
    node = node_by_name(pid, row["codigo"])
    gw = ".".join(row["ip"].split(".")[:3]) + ".1"
    cmds = [f"ip {row['ip']}/24 {gw}", "save", "show ip"]
    if dry_run:
        print(f"[dry-run] {row['codigo']}: {cmds}")
        return True
    host, port = vpcs_console(pid, node)
    out = send_vpcs_command(host, port, cmds)
    ok = row["ip"] in out
    print(f"{'OK ' if ok else 'FALLA'} {row['codigo']} -> {row['ip']} (gw {gw})")
    if not ok:
        print(out[-300:])
    return ok


def report() -> None:
    rows = load_reservas()
    print(f"{'Código':8} {'Nombre':28} {'Plan':12} {'VLAN':4} {'IP':15} {'MAC'}")
    for r in rows:
        print(f"{r['codigo']:8} {r['nombre']:28} {r['plan']:12} {r['vlan']:4} {r['ip']:15} {r['mac']}")
    print(f"\n{len(rows)} clientes: "
          f"{sum(1 for r in rows if r['plan']=='Hogar')} Hogar, "
          f"{sum(1 for r in rows if r['plan']=='HogarPlus')} HogarPlus, "
          f"{sum(1 for r in rows if r['plan']=='Negocio')} Negocio, "
          f"{sum(1 for r in rows if r['plan']=='Comunidad')} Comunidad")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.report or not (args.apply):
        report()
    if args.apply:
        pid = project_id()
        api("POST", f"/projects/{pid}/open")  # necesario para consolas
        rows = load_reservas()
        results = []
        for r in rows:
            if r["codigo"].startswith("C-R"):
                results.append(apply_vpcs(pid, r, args.dry_run))
        ok = sum(1 for x in results if x)
        print(f"\nVPCS configurados: {ok}/{len(results)}")
        return 0 if ok == len(results) else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
