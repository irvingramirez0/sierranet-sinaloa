"""Adjunta un ISO de seed cloud-init como CD-ROM a un nodo QEMU de GNS3.

Uso:
  python scripts\\attach_seed.py --node SRV-SERVICIOS --iso gns3\\images\\seed-servicios.iso
  python scripts\\attach_seed.py --node ISP-A --iso gns3\\images\\seed-isp-a.iso --project SierraNet-ISP
"""
import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3080/v2"


def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
        raise


def find_project(name: str) -> dict:
    projects = api("GET", "/projects")
    for p in projects:
        if p["name"] == name:
            return p
    raise SystemExit(f"no existe el proyecto {name}")


def find_node(pid: str, name: str) -> dict:
    for n in api("GET", f"/projects/{pid}/nodes"):
        if n["name"] == name:
            return n
    raise SystemExit(f"no existe el nodo {name}")


def attach(pid: str, node: dict, iso: pathlib.Path) -> dict:
    props = dict(node.get("properties") or {})
    props["cdrom_image"] = str(iso)
    props["platform"] = props.get("platform") or "x86_64"
    props["adapters"] = props.get("adapters") or 1
    props["ram"] = props.get("ram") or 512
    return api("PUT", f"/projects/{pid}/nodes/{node['node_id']}", properties=props)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", required=True)
    ap.add_argument("--iso", required=True)
    ap.add_argument("--project", default="SierraNet-ISP")
    args = ap.parse_args()

    iso = pathlib.Path(args.iso)
    if not iso.exists():
        raise SystemExit(f"no existe el ISO: {iso}")
    p = find_project(args.project)
    node = find_node(p["project_id"], args.node)
    if node.get("node_type") != "qemu":
        raise SystemExit(f"el nodo {args.node} no es QEMU (tipo {node.get('node_type')})")
    result = attach(p["project_id"], node, iso.resolve())
    print(f"ok {args.node} <- {iso} (cdrom_image={result.get('properties', {}).get('cdrom_image')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
