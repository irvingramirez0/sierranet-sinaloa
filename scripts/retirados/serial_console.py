"""Lee la consola de un nodo GNS3 por telnet o VNC, segun su console_type.

En GNS3, `console_type: telnet` en un nodo QEMU no significa "consola QEMU":
significa que el servidor conecta el puerto TCP del nodo al **primer puerto
serie** de la maquina virtual. Es decir, telnet ES la consola serie.

Con pfSense configurado con console="comconsole,vidconsole" en
/boot/loader.conf, el arranque completo (kernel + menu) sale por ttyS0, y este
script lo devuelve como TEXTO: sin capturas, sin OCR.

USO
  python -I scripts/serial_console.py --node PFSENSE --cmd "8" --cmd "pfctl -sr | wc -l"
  python -I scripts/serial_console.py --node PFSENSE --read 10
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


def node_info(nombre: str) -> dict:
    pid = next(p["project_id"] for p in api("/projects") if p["name"] == PROJECT)
    for n in api(f"/projects/{pid}/nodes"):
        if n["name"] == nombre:
            return n
    raise SystemExit(f"no existe el nodo {nombre}")


def limpiar_negociacion(datos: bytes) -> bytes:
    """Quita los comandos telnet (IAC ...) y deja solo el texto."""
    out = bytearray()
    i = 0
    while i < len(datos):
        b = datos[i]
        if b == IAC and i + 2 < len(datos):
            cmd = datos[i + 1]
            # WILL/WONT/DO/DONT son 3 bytes; SB...SE es variable y se descarta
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
    return bytes(out)


def leer(host: str, puerto: int, segundos: float, enviar: list[str] | None = None) -> str:
    s = socket.create_connection((host, puerto), timeout=10)
    s.settimeout(1.0)
    buf = b""
    t0 = time.time()
    env = list(enviar or [])
    enviado = 0
    while time.time() - t0 < segundos:
        try:
            trozo = s.recv(65536)
            if not trozo:
                break
            buf += trozo
        except socket.timeout:
            pass
        # Enviar los comandos uno a uno cuando la consola lleva un momento muda
        if env and time.time() - t0 > 1.0 and enviado < len(env):
            s.sendall((env[enviado] + "\r\n").encode())
            enviado += 1
            time.sleep(0.6)
    s.close()
    return limpiar_negociacion(buf).decode(errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", required=True)
    ap.add_argument("--cmd", action="append", default=[])
    ap.add_argument("--read", type=float, default=6.0)
    args = ap.parse_args()

    n = node_info(args.node)
    tipo = n.get("properties", {}).get("console_type") or "(frontend)"
    host = n.get("console_host") or "127.0.0.1"
    puerto = n.get("console")
    print(f"{args.node}: console_type={tipo!r} en {host}:{puerto}")

    texto = leer(host, int(puerto), args.read, args.cmd)
    print("--- salida de la consola ---")
    print(texto)
    print("--- fin ---")
    return 0


if __name__ == "__main__":
    sys.exit(main())
