"""Cliente mínimo para el monitor QEMU de un nodo GNS3.

El servidor de GNS3 expone el monitor de cada QEMU en un puerto TCP que
aparece en `qemu.log` (`-monitor tcp:127.0.0.1:NNNN`). Este script se conecta,
envía comandos y devuelve la salida. Sirve para saber si una VM está realmente
bloqueada o solo tiene la pantalla de consola desconectada.

USO
  python -I scripts\\qemu_mon.py --project SierraNet-ISP --node PFSENSE --cmd "info status"
  python -I scripts\\qemu_mon.py --project SierraNet-ISP --node PFSENSE --cmd "info block" --cmd "info network"
"""
from __future__ import annotations

import argparse
import pathlib
import re
import socket
import sys
import time
import urllib.request
import json

BASE = "http://127.0.0.1:3080/v2"
PROJECTS_DIR = pathlib.Path(r"D:\SierraNet-ISP\gns3\projects")


def api(path: str):
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return json.loads(r.read().decode())


def find_monitor_port(project_name: str, node_name: str) -> int | None:
    """Devuelve el puerto del monitor del nodo en ejecucion.

    Se lee de la linea de comandos del proceso, no de qemu.log: el log conserva
    los arranques anteriores y solo se escribe al lanzar la VM, asi que puede
    apuntar a un puerto ya cerrado.
    """
    import subprocess

    pid = None
    for p in api("/projects"):
        if p["name"] == project_name:
            pid = p["project_id"]
            break
    if pid is None:
        raise SystemExit(f"no existe el proyecto {project_name}")
    nid = None
    for n in api(f"/projects/{pid}/nodes"):
        if n["name"] == node_name:
            nid = n["node_id"]
            break
    if nid is None:
        raise SystemExit(f"no existe el nodo {node_name}")

    # -uuid es el node_id: identifica de forma unica el proceso del nodo.
    ps = (
        "Get-CimInstance Win32_Process -Filter \"Name='qemu-system-x86_64.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{nid}*' }} | "
        "ForEach-Object { $_.CommandLine }"
    )
    try:
        cmd = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return None
    m = re.search(r"-monitor tcp:127\.0\.0\.1:(\d+)", cmd)
    return int(m.group(1)) if m else None


def send(port: int, cmds: list[str], settle: float = 0.6) -> str:
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.settimeout(3)
        time.sleep(0.4)
        try:
            while s.recv(65536):
                break
        except socket.timeout:
            pass
        out = []
        for c in cmds:
            s.sendall((c + "\n").encode())
            time.sleep(settle)
            buf = b""
            try:
                while True:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
            except socket.timeout:
                pass
            out.append(f"$ {c}\n{buf.decode(errors='replace')}")
        return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="SierraNet-ISP")
    ap.add_argument("--node", required=True)
    ap.add_argument("--cmd", action="append", required=True)
    args = ap.parse_args()

    port = find_monitor_port(args.project, args.node)
    if port is None:
        raise SystemExit("no encuentro el puerto del monitor (¿el nodo esta arrancado?)")
    print(f"monitor de {args.node} en 127.0.0.1:{port}")
    print(send(port, args.cmd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
