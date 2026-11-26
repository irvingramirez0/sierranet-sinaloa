"""Control de arranque/parada por tandas de los nodos de SierraNet-ISP.

Uso:
  python scripts\\tandas.py --status
  python scripts\\tandas.py --start A          # PFSENSE + ISPs + NAT-OUT
  python scripts\\tandas.py --start B          # SW-CORE
  python scripts\\tandas.py --start C          # servidores
  python scripts\\tandas.py --start D          # VPCS
  python scripts\\tandas.py --start E          # Alpine clientes
  python scripts\\tandas.py --stop-all
  python scripts\\tandas.py --start-one PFSENSE
  python scripts\\tandas.py --stop-one PFSENSE
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3080/v2"
PROJECT = "SierraNet-ISP"

TANDAS = {
    "A": ["PFSENSE", "ISP-A", "ISP-B", "ISP-C", "NAT-OUT"],
    "B": ["SW-CORE"],
    "C": ["SRV-SERVICIOS", "SRV-NMS"],
    "D": [f"C-R{n:02d}" for n in range(1, 11)],
    "E": ["C-N01", "C-N02"],
}


def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
        return None


def pid_of() -> str:
    for p in api("GET", "/projects"):
        if p["name"] == PROJECT:
            return p["project_id"]
    raise SystemExit(f"no existe el proyecto {PROJECT}")


def nodes_of(pid: str) -> dict[str, dict]:
    return {n["name"]: n for n in api("GET", f"/projects/{pid}/nodes")}


def ensure_open(pid: str) -> None:
    api("POST", f"/projects/{pid}/open")


def status(pid: str) -> None:
    ns = nodes_of(pid)
    for name in sorted(ns):
        n = ns[name]
        print(f"{name:16} {n['node_type']:8} {n['status']}")


def start(pid: str, names: list[str], wait: int = 180) -> bool:
    ensure_open(pid)
    ns = nodes_of(pid)
    ok = True
    for name in names:
        if name not in ns:
            print(f"FALTA {name}")
            ok = False
            continue
        n = ns[name]
        if n["status"] == "started":
            print(f"ya arrancado {name}")
            continue
        r = api("POST", f"/projects/{pid}/nodes/{n['node_id']}/start")
        if r is None:
            print(f"FALLA start {name}")
            ok = False
            continue
        print(f"start {name}")
    # wait for all requested nodes to be started
    pending = set(names)
    deadline = time.time() + wait
    while pending and time.time() < deadline:
        time.sleep(3)
        cur = nodes_of(pid)
        pending = {n for n in pending if cur.get(n, {}).get("status") != "started"}
    for name in names:
        st = nodes_of(pid).get(name, {}).get("status", "?")
        print(f"{name:16} {st}")
        if st != "started":
            ok = False
    return ok


def stop(pid: str, names: list[str]) -> None:
    ns = nodes_of(pid)
    for name in names:
        n = ns.get(name)
        if not n:
            print(f"FALTA {name}")
            continue
        if n["status"] == "stopped":
            print(f"ya parado {name}")
            continue
        api("POST", f"/projects/{pid}/nodes/{n['node_id']}/stop")
        print(f"stop {name}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--start", choices=list(TANDAS))
    ap.add_argument("--stop", choices=list(TANDAS))
    ap.add_argument("--start-one")
    ap.add_argument("--stop-one")
    ap.add_argument("--stop-all", action="store_true")
    ap.add_argument("--wait", type=int, default=180)
    args = ap.parse_args()

    pid = pid_of()
    if args.status:
        status(pid)
        return 0
    if args.start:
        return 0 if start(pid, TANDAS[args.start], args.wait) else 1
    if args.stop:
        stop(pid, TANDAS[args.stop])
        return 0
    if args.start_one:
        return 0 if start(pid, [args.start_one], args.wait) else 1
    if args.stop_one:
        stop(pid, [args.stop_one])
        return 0
    if args.stop_all:
        ns = nodes_of(pid)
        stop(pid, [n for n in ns if ns[n]["node_type"] != "cloud"])
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
