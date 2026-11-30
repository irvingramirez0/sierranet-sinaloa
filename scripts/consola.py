#!/usr/bin/env python3
"""Consola fiable para cualquier invitado GNS3, con UNA sola conexion.

POR QUE UNA SOLA CONEXION
  `Canal.key()` abre y cierra el monitor por cada tecla. Con secuencias largas
  eso deja decenas de sockets en FIN_WAIT_2 y el monitor empieza a rechazar
  conexiones; ademas las pulsaciones se pierden entre conexiones. Aqui se abre
  una vez, se teclea todo, se captura y se cierra.

LIMITES DEL PROTOCOLO (verificados)
  - el comando se corta a ~40 caracteres: usar lineas cortas
  - 0.55 s por tecla; menos corrompe el tecleo
  - el paginador `more` se queda el teclado: hay que mandar ctrl-c antes
  - el shell del root de pfSense es /bin/csh

USO
  python -I scripts/consola.py NODO "cmd1" "cmd2" ... --cap cap/x.png
  python -I scripts/consola.py SRV-NMS --cap cap/nms.png
"""
from __future__ import annotations

import argparse
import pathlib
import socket
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import qemu_key  # noqa: E402
import qemu_mon  # noqa: E402

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")


class Consola:
    def __init__(self, nodo: str, proyecto: str = "SierraNet-ISP"):
        puerto = qemu_mon.find_monitor_port(proyecto, nodo)
        if puerto is None:
            raise SystemExit(f"{nodo}: sin monitor QEMU (nodo detenido?)")
        self.puerto = puerto
        self.nodo = nodo
        self.s = socket.create_connection(("127.0.0.1", puerto), timeout=10)
        self.s.settimeout(1.5)
        time.sleep(0.6)
        self._drenar()

    def _drenar(self, segundos: float = 1.2) -> bytes:
        buf = b""
        t0 = time.time()
        while time.time() - t0 < segundos:
            try:
                t = self.s.recv(65536)
                if not t:
                    break
                buf += t
            except socket.timeout:
                break
        return buf

    def _enviar(self, orden: str, espera: float = 0.12) -> None:
        self.s.sendall((orden + "\n").encode())
        time.sleep(espera)

    def tecla(self, nombre: str, espera: float = 0.12) -> None:
        self._enviar(f"sendkey {nombre}", espera)

    def texto(self, cadena: str, pausa: float = 0.55) -> None:
        for ch in cadena:
            k = qemu_key.tecla(ch)
            if k is None:
                continue
            self._enviar(f"sendkey {k}", pausa)

    def shell(self, linea: str, espera: float = 2.5, pausa: float = 0.55) -> None:
        # Aviso util: el protocolo corta el comando pasado ese tamano.
        if len(linea) > 40:
            print(f"  AVISO: {len(linea)} chars, puede cortarse: {linea[:40]}...")
        self.texto(linea, pausa)
        self.tecla("ret")
        time.sleep(espera)

    def despertar(self) -> None:
        self.tecla("ctrl-c", 0.6)
        time.sleep(0.4)
        self.tecla("ret", 1.2)
        self._drenar(1.0)

    def captura(self, destino: str | pathlib.Path) -> pathlib.Path:
        destino = pathlib.Path(destino)
        if not destino.is_absolute():
            destino = RAIZ / destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        ppm = destino.with_suffix(".ppm")
        if ppm.exists():
            ppm.unlink()
        self._enviar(f"screendump {str(ppm).replace(chr(92), '/')}", 2.0)
        self._drenar(1.0)
        if not ppm.exists():
            raise SystemExit(f"{self.nodo}: screendump no genero {ppm}")
        from PIL import Image
        Image.open(ppm).save(destino)
        ppm.unlink()
        return destino

    def cerrar(self) -> None:
        try:
            self.s.close()
        except OSError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("nodo")
    ap.add_argument("comandos", nargs="*")
    ap.add_argument("--cap")
    ap.add_argument("--espera", type=float, default=2.5)
    ap.add_argument("--pausa", type=float, default=0.55)
    ap.add_argument("--no-despertar", action="store_true")
    a = ap.parse_args()

    c = Consola(a.nodo)
    try:
        if not a.no_despertar:
            c.despertar()
        for cmd in a.comandos:
            c.shell(cmd, espera=a.espera, pausa=a.pausa)
        if a.cap:
            print("captura:", c.captura(a.cap))
    finally:
        c.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
