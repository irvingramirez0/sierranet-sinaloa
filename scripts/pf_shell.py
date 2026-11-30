"""Ejecuta comandos en el shell de un invitado y guarda la pantalla.

POR QUE EXISTE
  Teclear en la consola de GNS3 se corrompe de dos maneras distintas, y las dos
  ya se cobraron horas en este proyecto:

    1. Pulsacion rapida. Con menos de ~0.5 s por tecla el invitado pierde
       caracteres: `grep` llega como `grep` o como `grp`, y el diagnostico
       acaba sobre un comando que nunca se ejecuto. Por eso se usa el canal
       lento (0.55 s), el mismo que ya usa pf_apply_config.py.
    2. Paginador. Cualquier salida de mas de una pantalla deja `more` esperando
       una tecla; los comandos siguientes se los come el paginador y el prompt
       deja de responder. Se desactiva con `setenv PAGER cat`.

USO
  python -I scripts/pf_shell.py PFSENSE "ifconfig em8.10"
  python -I scripts/pf_shell.py PFSENSE --comando "uname -a" --salida cap/x.png
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from canal import Canal  # noqa: E402

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")


def ejecutar(nodo: str, comandos: list[str], salida: str,
             pausa: float = 0.55, espera: float = 2.0) -> pathlib.Path:
    """Teclea cada comando con el canal lento y captura la pantalla final."""
    c = Canal(nodo)
    # Sin paginador: `more` se come los comandos siguientes.
    c.shell("setenv PAGER cat", pausa=0.3, espera=1.0)
    for cmd in comandos:
        # El shell del root de pfSense es csh: no hay redirecciones raras ni
        # comodines que merezcan la pena; y los comandos largos se parten.
        c.shell(cmd, pausa=pausa, espera=espera)
    destino = pathlib.Path(salida)
    if not destino.is_absolute():
        destino = RAIZ / destino
    for intento in (1, 2):
        try:
            return c.captura(destino, espera=2.0)
        except SystemExit:
            if intento == 2:
                raise
            time.sleep(1.5)
            c.key("ret")
    raise SystemExit("sin captura")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("nodo")
    ap.add_argument("comandos", nargs="*")
    ap.add_argument("--comando", action="append", default=[])
    ap.add_argument("--salida", default="Evidencias/tmp/pf_shell.png")
    ap.add_argument("--pausa", type=float, default=0.55)
    ap.add_argument("--espera", type=float, default=2.0)
    a = ap.parse_args()
    cmds = a.comandos + a.comando
    if not cmds:
        ap.error("indica al menos un comando")
    print(ejecutar(a.nodo, cmds, a.salida, a.pausa, a.espera))
    return 0


if __name__ == "__main__":
    sys.exit(main())
