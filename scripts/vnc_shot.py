"""Captura la pantalla de una consola VNC de GNS3 a un PNG (para leer lo que imprime).

Uso:
  python scripts/vnc_shot.py 5900 salida.png [--wait 1.5] [--retries 50]
"""
import argparse
import time

from vncdotool import api


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("port", type=int)
    ap.add_argument("out")
    ap.add_argument("--wait", type=float, default=1.5)
    ap.add_argument("--retries", type=int, default=60)
    a = ap.parse_args()

    c = api.connect(f"127.0.0.1::{a.port}")
    for _ in range(a.retries):
        if c.protocol is not None:
            break
        time.sleep(0.2)
    time.sleep(a.wait)
    c.captureScreen(a.out)
    print(f"captura guardada en {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
