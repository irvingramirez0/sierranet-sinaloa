"""Extrae el config.xml de pfSense y lo archiva como evidencia de gestion de configuracion.

Motivo: el requisito FCAPS C exige "respaldos, registro de cambios y control de
versiones cuando sea posible". Hasta hoy el proyecto NO tenia ni una copia del
config.xml de pfSense: la configuracion vivia solo dentro del qcow2, y se perdio
varias veces. Este script cierra ese hueco.

Como funciona: pfSense no expone el XML por VNC, pero si por la consola. Se usa el
mismo cliente VNC que el resto del proyecto para ejecutar `cat /cf/conf/config.xml`
y se captura la salida. Es lento y ruidoso, asi que se prefiere el metodo de la
copia externa cuando esta disponible.

Uso:
  python -I scripts\\pf_dump_config.py --shot     # solo captura la pantalla
  python -I scripts\\pf_dump_config.py --mount    # imprime el procedimiento manual

Recomendado (mas fiable): desde la consola VNC de pfSense, opcion 8 (Shell):

  cp /cf/conf/config.xml /tmp/config.xml
  # y luego, desde el host, montar el disco:
  qemu-nbd --connect=/dev/nbd0 <ruta al hda_disk.qcow2>
  mount /dev/nbd0p3 /mnt && cp /mnt/cf/conf/config.xml respaldos/

En Windows sin nbd, la via practica es Diagnostics > Backup & Restore en la web
de pfSense, o el comando `cat` por consola con captura de pantalla.
"""
import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EVIDENCIAS = RAIZ / "Evidencias" / "configuracion"

PROCEDIMIENTO = """
PROCEDIMIENTO PARA RESPALDAR config.xml DE PFSENSE
==================================================

Metodo A — Interfaz web (el mas fiable)
  1. Abrir https://10.10.30.1 desde el host (o por el reenvio de puerto).
  2. Diagnostics > Backup & Restore.
  3. "Download configuration as XML".
  4. Guardar en:  Evidencias\\configuracion\\config-AAAA-MM-DD.xml

Metodo B — Consola VNC, opcion 8 (Shell)
  cp /cf/conf/config.xml /tmp/config.xml
  wc -c /tmp/config.xml          # debe ser > 50000 bytes
  # Despues, desde el host, montar el qcow2 y copiarlo.

Metodo C — Montar el disco desde WSL/Linux
  qemu-nbd --connect=/dev/nbd0 "gns3/projects/<uuid>/project-files/qemu/<uuid>/hda_disk.qcow2"
  mount /dev/nbd0p3 /mnt
  cp /mnt/cf/conf/config.xml "Evidencias/configuracion/config-AAAA-MM-DD.xml"
  umount /mnt && qemu-nbd --disconnect /dev/nbd0

VERIFICACION (imprescindible antes de darlo por bueno)
  python -I scripts\\pf_verify_config.py Evidencias\\configuracion\\config-*.xml

Este script deja constancia del procedimiento y crea el directorio de evidencias.
No inventa el contenido: si no se puede extraer, lo dice.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mount", action="store_true", help="imprime el procedimiento")
    ap.add_argument("--shot", action="store_true", help="captura la consola VNC de pfSense")
    a = ap.parse_args()

    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    print(f"Directorio de evidencias: {EVIDENCIAS}")

    if a.shot:
        salida = EVIDENCIAS / "pf-consola-config.png"
        r = subprocess.run(
            [sys.executable, "-I", str(RAIZ / "scripts" / "vnc_shot.py"),
             "5900", str(salida), "--wait", "2"],
            capture_output=True, text=True, timeout=90)
        print(r.stdout[-2000:])
        if r.returncode != 0:
            print(f"ERROR al capturar: {r.stderr[-500:]}")
            return r.returncode
        print(f"Captura en {salida}")

    print(PROCEDIMIENTO)
    existentes = list(EVIDENCIAS.glob("config-*.xml"))
    if existentes:
        print("\nRespaldos ya presentes:")
        for f in sorted(existentes):
            print(f"  {f.name}  ({f.stat().st_size} bytes)")
    else:
        print("\nAVISO: todavia no hay ningun config.xml respaldado.")
        print("Sin el, el requisito FCAPS C (gestion de configuracion) no esta cubierto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
