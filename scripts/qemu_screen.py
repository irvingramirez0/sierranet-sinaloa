"""Captura el framebuffer del invitado por el monitor QEMU (sin VNC).

Motivo: la consola VNC de GNS3 se queda mostrando una imagen vieja cuando el
invitado deja de refrescar la salida VGA, de modo que una pantalla congelada no
distingue entre "el SO arranco y no escribe" y "la VM esta corriendo codigo
basura". `screendump` lee la memoria de video real.

USO
  python -I scripts\\qemu_screen.py --node PFSENSE --out cap/pf-real.png
"""
from __future__ import annotations

import argparse
import pathlib
import sys

# `python -I` no incluye el directorio del script en sys.path, asi que se anade
# aqui para poder importar qemu_mon sin depender de PYTHONPATH.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qemu_mon


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="SierraNet-ISP")
    ap.add_argument("--node", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    port = qemu_mon.find_monitor_port(args.project, args.node)
    if port is None:
        raise SystemExit("no encuentro el monitor (¿nodo arrancado?)")

    out = pathlib.Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()

    # QEMU espera barras normales en la ruta, incluso en Windows.
    ruta = str(out).replace("\\", "/")
    print(qemu_mon.send(port, [f"screendump {ruta}"], settle=2.0))
    print(f"captura: {out}  existe={out.exists()}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    sys.exit(main())
