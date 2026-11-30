"""Consola serie interactiva para nodos GNS3 con console_type=telnet.

Diferencia con serial_console.py: este script mantiene UNA sola conexion y
espera a que la salida se estabilice antes de enviar el siguiente comando,
en lugar de enviar todo a ciegas. Asi funciona con prompts (login) y con
comandos que tardan (pfctl, fsck).

USO
  python -I scripts/pf_sh.py "root" "sierra2026" "cat /etc/pfSense-version"
  python -I scripts/pf_sh.py --node PFSENSE --timeout 5 "pfctl -sr | wc -l"
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:3080/v2"
PROJECT = "SierraNet-ISP"

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


def api(path: str):
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return json.loads(r.read().decode())


def console_port(nombre: str) -> tuple[str, int]:
    pid = next(p["project_id"] for p in api("/projects") if p["name"] == PROJECT)
    for n in api(f"/projects/{pid}/nodes"):
        if n["name"] == nombre:
            host = n.get("console_host") or "127.0.0.1"
            return host, int(n["console"])
    raise SystemExit(f"no existe el nodo {nombre}")


def limpiar(datos: bytes) -> str:
    out = bytearray()
    i = 0
    while i < len(datos):
        b = datos[i]
        if b == IAC and i + 2 < len(datos):
            cmd = datos[i + 1]
            if cmd in (WILL, WONT, DO, DONT):
                i += 3
                continue
            if cmd == SB:
                while i + 1 < len(datos) and not (datos[i] == IAC and datos[i + 1] == SE):
                    i += 1
                i += 2
                continue
            i += 2
            continue
        if b != 13:
            out.append(b)
        i += 1
    return out.decode(errors="replace")


def esperar(s: socket.socket, quieto: float, maximo: float) -> str:
    """Lee hasta que la salida se queda muda `quieto` segundos."""
    s.settimeout(0.4)
    buf = b""
    t0 = time.time()
    ultimo = time.time()
    while time.time() - t0 < maximo:
        try:
            trozo = s.recv(65536)
            if not trozo:
                break
            buf += trozo
            ultimo = time.time()
        except socket.timeout:
            if buf and time.time() - ultimo >= quieto:
                break
    return limpiar(buf)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", default="PFSENSE")
    ap.add_argument("--raw", action="store_true",
                    help="conecta al puerto serie de QEMU (5001) en vez del proxy GNS3")
    ap.add_argument("--timeout", type=float, default=8.0, help="silencio que cierra una lectura")
    ap.add_argument("--max", type=float, default=60.0, help="maximo por comando")
    ap.add_argument("cmds", nargs="*", help="comandos a enviar; '-' lee de stdin")
    args = ap.parse_args()

    host, puerto = console_port(args.node)
    # 5000 es el proxy de GNS3 y se queda en la negociacion telnet; 5001 es el
    # puerto serie real de QEMU (-serial telnet:...:5001) y entrega texto plano.
    if args.raw and puerto == 5000:
        puerto = 5001
    print(f"### {args.node} consola {host}:{puerto}", file=sys.stderr)

    cmds = list(args.cmds)
    if cmds == ["-"]:
        cmds = [l.rstrip("\n") for l in sys.stdin]

    s = socket.create_connection((host, puerto), timeout=10)

    # GNS3 abre la consola con negociacion telnet (WILL ECHO, WILL SGA,
    # WILL BINARY, DO BINARY), pero NO necesita respuesta: cuando el cliente
    # contesta, el proxy cierra la conexion con WSAECONNABORTED. Se prueba
    # primero sin negociar y solo se responde si el invitado no emite nada.
    s.settimeout(2)
    saludo = b""
    try:
        saludo = s.recv(256)
    except socket.timeout:
        pass

    # Despertar la consola para que emita el prompt actual
    s.sendall(b"\r\n")
    print(esperar(s, 2.0, 8.0), end="")

    for c in cmds:
        s.sendall((c + "\r\n").encode())
        salida = esperar(s, args.timeout, args.max)
        print(salida, end="")
        if not salida.endswith("\n"):
            print()
    s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
