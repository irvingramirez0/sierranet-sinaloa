#!/usr/bin/env python3
"""Abre las consolas de los nodos de SierraNet en VENTANAS visibles.

POR QUE EXISTE
  El monitor QEMU (`sendkey`) sirve para automatizar, pero es fragil: ~40
  caracteres por comando, 0.55 s por tecla y saturacion de sockets si se
  abre/cierra conexion por tecla. Para trabajo manual e didactico es mejor
  una ventana de verdad: se ve lo que se teclea y se puede copiar/pegar.

QUE ABRE
  - QEMU (PFSENSE, ISP-A/B/C, SRV-NMS, SRV-SERVICIOS) -> tvnviewer (VNC)
  - VPCS (C-R01..C-R10, C-N01/C-N02)                 -> puTTY (telnet)
  - Tambien puede abrir la web de Zabbix en el navegador.

USO
  python -I scripts/abrir_consolas.py                 # las clave (router+ISPs+servidores)
  python -I scripts/abrir_consolas.py --todos         # todos, incluidos los 12 VPCS
  python -I scripts/abrir_consolas.py --solo PFSENSE SRV-NMS
  python -I scripts/abrir_consolas.py --zabbix        # ademas abre la web de Zabbix
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import urllib.request
import webbrowser

BASE = "http://127.0.0.1:3080/v2"
PROYECTO = "SierraNet-ISP"

GNS3_DIR = pathlib.Path(r"C:\Program Files\GNS3")
TVNVIEWER = GNS3_DIR / "tvnviewer.exe"
PUTTY = GNS3_DIR / "putty_standalone.exe"

# Nodos que se abren por defecto: el router, los proveedores y los servidores.
CLAVE = ["PFSENSE", "ISP-A", "ISP-B", "ISP-C", "SRV-NMS", "SRV-SERVICIOS"]


def api(path: str):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode())


def project_id() -> str:
    for p in api("/projects"):
        if p["name"] == PROYECTO:
            return p["project_id"]
    raise SystemExit(f"no existe el proyecto {PROYECTO} en GNS3")


def nodos(pid: str) -> list[dict]:
    return api(f"/projects/{pid}/nodes")


def abrir(nodo: dict) -> str | None:
    """Abre la consola del nodo. Devuelve el comando usado, o None si no aplica."""
    tipo = nodo["node_type"]
    consola = nodo.get("console")
    nombre = nodo["name"]

    if consola in (None, "", 0) or nodo.get("console_type") == "none":
        return None

    if tipo == "qemu" and nodo.get("console_type") == "vnc":
        if not TVNVIEWER.exists():
            return f"(falta {TVNVIEWER})"
        # TigerVNC: host::puerto para puerto directo (no numero de display).
        cmd = [str(TVNVIEWER), f"localhost::{consola}"]
        subprocess.Popen(cmd, cwd=str(GNS3_DIR))
        return " ".join(cmd)

    if tipo == "vpcs" and nodo.get("console_type") == "telnet":
        if not PUTTY.exists():
            return f"(falta {PUTTY})"
        cmd = [str(PUTTY), "-telnet", "-P", str(consola), "127.0.0.1"]
        subprocess.Popen(cmd, cwd=str(GNS3_DIR))
        return " ".join(cmd)

    # ethernet_switch y otros: su consola es telnet tambien
    if nodo.get("console_type") == "telnet" and PUTTY.exists():
        cmd = [str(PUTTY), "-telnet", "-P", str(consola), "127.0.0.1"]
        subprocess.Popen(cmd, cwd=str(GNS3_DIR))
        return " ".join(cmd)

    return f"({tipo}/{nodo.get('console_type')}: sin visor)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--todos", action="store_true",
                    help="abre tambien los 12 clientes VPCS")
    ap.add_argument("--solo", nargs="+", metavar="NODO",
                    help="solo estos nodos")
    ap.add_argument("--zabbix", action="store_true",
                    help="abre ademas la web de Zabbix en el navegador")
    ap.add_argument("--puerto-zabbix", default="28080",
                    help="puerto local donde esta reenviada la web de Zabbix")
    a = ap.parse_args()

    if not TVNVIEWER.exists() and not PUTTY.exists():
        raise SystemExit(
            f"no encuentro los visores en {GNS3_DIR}.\n"
            "Abre GNS3 y usa el menu contextual de cada nodo: 'Console'.")

    pid = project_id()
    ns = {n["name"]: n for n in nodos(pid)}

    if a.solo:
        objetivo = a.solo
    elif a.todos:
        objetivo = sorted(ns)
    else:
        objetivo = CLAVE

    faltan = [n for n in objetivo if n not in ns]
    if faltan:
        print(f"AVISO: no existen en la topologia: {faltan}")

    print(f"abriendo consolas ({len(objetivo)} nodos)...\n")
    abiertas = 0
    for nombre in objetivo:
        n = ns.get(nombre)
        if not n:
            continue
        if n["status"] != "started":
            print(f"  {nombre:<16} PARADO  <-- arrancalo en GNS3 y repite")
            continue
        usado = abrir(n)
        if usado is None:
            print(f"  {nombre:<16} sin consola (nodo cloud)")
        elif usado.startswith("("):
            print(f"  {nombre:<16} {usado}")
        else:
            print(f"  {nombre:<16} OK   {usado}")
            abiertas += 1

    print(f"\n{abiertas} ventanas abiertas.")

    if a.zabbix:
        url = f"http://127.0.0.1:{a.puerto_zabbix}/"
        print(f"abriendo Zabbix: {url}")
        webbrowser.open(url)

    return 0


if __name__ == "__main__":
    sys.exit(main())
