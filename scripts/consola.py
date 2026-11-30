"""Consola de un invitado GNS3 leida por el monitor QEMU (screendump + sendkey).

POR QUE EXISTE
  Las sesiones anteriores perdieron horas por tres fallos distintos que este
  modulo resuelve de una vez:

    1. La consola VNC de GNS3 se desincroniza y corrompe el tecleo.
       -> Sendkey del monitor QEMU inyecta eventos de teclado reales.
    2. Una conexion al monitor puede quedar con bytes pendientes y no emitir
       el prompt que se espera (el race que colgaba a qemu_mon).
       -> Cada operacion abre una conexion nueva, la drena y la cierra.
    3. Hay que "ver" la pantalla para saber que paso.
       -> screendump devuelve un PPM que se lee como imagen real, sin OCR.

  Los teclados del invitado son ESPAÑOLES (verificado en vivo). El mapa de
  caracteres esta en qemu_key.py y se reutiliza aqui.

USO
  from consola import Consola
  c = Consola("PFSENSE")
  c.enter()                 # "ret"
  c.escribir("wc -c /tmp/x"); c.enter()
  c.captura("cap/v2/x.png") # guarda PNG legible de la pantalla
"""
from __future__ import annotations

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
        self.nodo = nodo
        self.proyecto = proyecto
        self._puerto: int | None = None

    # -- monitor ------------------------------------------------------------
    @property
    def puerto(self) -> int:
        if self._puerto is None:
            p = qemu_mon.find_monitor_port(self.proyecto, self.nodo)
            if p is None:
                raise SystemExit(f"{self.nodo}: sin monitor (¿nodo detenido?)")
            self._puerto = p
        return self._puerto

    def _conectar(self) -> socket.socket:
        s = socket.create_connection(("127.0.0.1", self.puerto), timeout=10)
        s.settimeout(1.5)
        return s

    def _drenar(self, s: socket.socket) -> None:
        try:
            while True:
                if not s.recv(65536):
                    return
        except socket.timeout:
            return

    def comando(self, texto: str, espera: float = 0.25) -> str:
        """Envia un comando al MONITOR de QEMU (no al invitado)."""
        with self._conectar() as s:
            self._drenar(s)
            s.sendall((texto + "\n").encode())
            time.sleep(espera)
            return self._drenar_texto(s)

    def _drenar_texto(self, s: socket.socket) -> str:
        buf = b""
        try:
            while True:
                t = s.recv(65536)
                if not t:
                    break
                buf += t
        except socket.timeout:
            pass
        return buf.decode(errors="replace")

    # -- teclado ------------------------------------------------------------
    def key(self, nombre: str, pausa: float = 0.03) -> None:
        self.comando(f"sendkey {nombre}", espera=pausa)

    def escribir(self, texto: str, delay: float = 0.04) -> None:
        for ch in texto:
            k = qemu_key.tecla(ch)
            if k is None:
                raise SystemExit(f"caracter sin mapeo de teclado: {ch!r}")
            self.key(k, pausa=delay)

    def enter(self, espera: float = 0.35) -> None:
        self.key("ret", pausa=espera)

    def linea(self, texto: str, espera: float = 0.6) -> None:
        self.escribir(texto)
        self.enter(espera)

    # -- pantalla -----------------------------------------------------------
    def captura(self, destino: str | pathlib.Path, espera: float = 1.6) -> pathlib.Path:
        destino = pathlib.Path(destino)
        if not destino.is_absolute():
            destino = RAIZ / destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        ppm = destino.with_suffix(".ppm")
        if ppm.exists():
            ppm.unlink()
        ruta = str(ppm).replace("\\", "/")
        self.comando(f"screendump {ruta}", espera=espera)
        if not ppm.exists():
            raise SystemExit(f"{self.nodo}: screendump no produjo {ppm}")
        from PIL import Image
        Image.open(ppm).save(destino)
        ppm.unlink()
        return destino

    def pantalla(self) -> str:
        """Devuelve la pantalla como texto de depuracion (sin OCR real)."""
        return f"{self.nodo} -> {self.captura('cap/v2/_ultimo.png')}"
