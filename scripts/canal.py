"""Canal de consola fiable para invitados GNS3 via monitor QEMU.

PROBLEMA QUE RESUELVE
  El monitor QEMU es un protocolo de linea con eco y secuencias de control
  (\x1b[K, \x1b[D). Si se envia la siguiente orden antes de drenar la
  respuesta anterior, los bytes se intercalan y el tecleo llega corrupto
  (se han visto lineas como "http://192.168t-fetch" o "_c" en vez de "/c").
  Ademas, cada conexion nueva al monitor debe drenarse antes de usar.

USO
  from canal import Canal
  c = Canal('PFSENSE')
  c.comando_shell('ls -l /tmp')
  c.captura('cap/v2/x.png')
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


class Canal:
    def __init__(self, nodo: str, proyecto: str = "SierraNet-ISP"):
        self.nodo = nodo
        self.puerto = qemu_mon.find_monitor_port(proyecto, nodo)
        if self.puerto is None:
            raise SystemExit(f"{nodo}: sin monitor QEMU (¿nodo detenido?)")

    # -- transporte ---------------------------------------------------------
    def _abrir(self) -> socket.socket:
        s = socket.create_connection(("127.0.0.1", self.puerto), timeout=10)
        s.settimeout(1.2)
        return s

    @staticmethod
    def _drenar(s: socket.socket, maximo: float = 3.0) -> None:
        """Lee TODO lo pendiente hasta quedar en silencio `maximo` segundos."""
        t0 = time.time()
        while time.time() - t0 < maximo:
            try:
                if not s.recv(65536):
                    return
            except socket.timeout:
                return

    def _enviar(self, orden: str, espera: float = 0.35) -> None:
        """Envia una orden al monitor con conexion nueva y drenada."""
        with self._abrir() as s:
            self._drenar(s, 1.0)
            s.sendall((orden + "\n").encode())
            time.sleep(espera)
            self._drenar(s, 1.5)

    def comando_monitor(self, orden: str, espera: float = 1.0) -> str:
        """Envia una orden al monitor y devuelve su salida como texto."""
        with self._abrir() as s:
            self._drenar(s, 1.0)
            s.sendall((orden + "\n").encode())
            time.sleep(espera)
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

    # alias usado por scripts antiguos
    comando_monitor_externo = comando_monitor

    # -- teclado ------------------------------------------------------------
    def key(self, nombre: str, pausa: float = 0.05) -> None:
        self._enviar(f"sendkey {nombre}", espera=pausa)

    def texto(self, cadena: str, pausa: float = 0.10) -> None:
        """Teclea caracter a caracter. Pausa generosa: el invitado es lento."""
        for ch in cadena:
            k = qemu_key.tecla(ch)
            if k is None:
                raise SystemExit(f"caracter sin mapeo: {ch!r}")
            self.key(k, pausa)

    def shell(self, linea: str, pausa: float = 0.10, espera: float = 0.9) -> None:
        """Teclea una linea completa en el shell del invitado."""
        self.texto(linea, pausa)
        self.key("ret", pausa)
        time.sleep(espera)

    def desbloquear(self, intentos: int = 3) -> None:
        """Recupera el teclado si el paginador (`more`) lo ha secuestrado.

        Sintoma tipico: las letras aparecen en pantalla pero nada se ejecuta,
        porque el enter se lo come el paginador en vez del shell. `q` no
        siempre basta (el paginador de pfSense no lo respeta cuando la salida
        llego ya completa); ctrl-c si.
        """
        for _ in range(intentos):
            self.key("ctrl-c", pausa=0.6)
            time.sleep(0.4)
        self.key("ret", pausa=1.0)

    # -- pantalla -----------------------------------------------------------
    def captura(self, destino: str | pathlib.Path, espera: float = 2.0) -> pathlib.Path:
        destino = pathlib.Path(destino)
        if not destino.is_absolute():
            destino = RAIZ / destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        ppm = destino.with_suffix(".ppm")
        if ppm.exists():
            ppm.unlink()
        self._enviar(f"screendump {str(ppm).replace(chr(92), '/')}", espera=espera)
        if not ppm.exists():
            raise SystemExit(f"{self.nodo}: screendump no genero {ppm}")
        from PIL import Image
        Image.open(ppm).save(destino)
        ppm.unlink()
        return destino
