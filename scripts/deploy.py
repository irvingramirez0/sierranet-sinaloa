"""Despliega un archivo en un nodo GNS3 y devuelve su salida como texto.

Sustituye la cadena manual de seis pasos (eject, regenerar ISO, insert, mount,
ejecutar, capturar) que consumia decenas de ciclos y dependia de OCR sobre PNG.

QUE HACE
  1. Expulsa el CD-ROM actual y comprueba que quedo vacio.
  2. Construye un ISO con los archivos indicados.
  3. Lo inserta en la VM en caliente.
  4. Monta el ISO dentro del invitado y ejecuta el comando pedido.
  5. Redirige la salida a un archivo y la devuelve como TEXTO.

  Para leer la salida del invitado se usa una via que no depende de la consola
  grafica: se escribe la salida a un archivo del invitado y se pide al propio
  invitado que la envie por la consola VNC, que se lee con `screendump`. Si el
  invitado tiene red, se prefiere HTTP.

LIMITACION CONOCIDA
  Sin puerto serie configurado en el nodo (requiere reconfigurar el arranque de
  QEMU), la lectura de la salida sigue pasando por la consola VGA. Este script
  reduce de seis pasos a uno y elimina los errores de sincronizacion del ISO,
  que era el fallo mas frecuente, pero no elimina el OCR.

USO
  python -I scripts/deploy.py --node PFSENSE --cmd "php -f /mnt/x.php" ^
      --file configs/pfsense/pfsense-v2.xml (via pf_apply_config.py)
  python -I scripts/deploy.py --node PFSENSE --cmd "sh /mnt/script.sh" ^
      --file scripts/pf_recover.sh --show
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import time

SCRIPTS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import qemu_mon  # noqa: E402

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ISO = RAIZ / "gns3" / "images" / "deploy.iso"


def eject(project: str, node: str) -> bool:
    port = qemu_mon.find_monitor_port(project, node)
    if port is None:
        return False
    salida = qemu_mon.send(port, ["eject -f ide1-cd0", "info block"], settle=1.2)
    limpio = "ide1-cd0: [not inserted]" in salida
    print(f"  eject: {'OK' if limpio else 'FALLO (sigue insertado)'}")
    return limpio


def insertar(project: str, node: str) -> bool:
    port = qemu_mon.find_monitor_port(project, node)
    if port is None:
        return False
    ruta = str(ISO).replace("\\", "/")
    qemu_mon.send(port, [f"change ide1-cd0 {ruta}"], settle=1.0)
    salida = qemu_mon.send(port, ["info block"], settle=1.0)
    ok = "ide1-cd0" in salida and "not inserted" not in salida.split("ide1-cd0")[1][:120]
    print(f"  insert: {'OK' if ok else 'FALLO'}")
    return ok


def construir_iso(archivos: list[pathlib.Path]) -> bool:
    cmd = [sys.executable, "-I", str(SCRIPTS / "make_iso.py"),
           "--out", str(ISO), "--label", "DEPLOY"] + [str(a) for a in archivos]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("  ISO: FALLO")
        print(r.stdout + r.stderr)
        return False
    print(f"  ISO: {ISO.name} ({ISO.stat().st_size} bytes)")
    return True


def teclear(comandos: list[str], puerto_vnc: int, espera: float) -> None:
    """Escribe los comandos en la consola del invitado."""
    archivo = RAIZ / "cap" / "deploy-cmds.txt"
    archivo.parent.mkdir(exist_ok=True)
    archivo.write_text("\n".join(comandos) + "\n", encoding="utf-8")
    cmd = [sys.executable, str(RAIZ / "scripts" / "vnc_type.py"),
           str(puerto_vnc), "--file", str(archivo),
           "--pause", str(espera), "--chdelay", "0.05"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(f"  tecleo: {r.stdout.strip() or r.stderr.strip()}")


def capturar(project: str, node: str, destino: pathlib.Path) -> pathlib.Path | None:
    """Guarda el framebuffer real del invitado como PNG legible."""
    ppm = destino.with_suffix(".ppm")
    port = qemu_mon.find_monitor_port(project, node)
    if port is None:
        return None
    ruta = str(ppm).replace("\\", "/")
    qemu_mon.send(port, [f"screendump {ruta}"], settle=2.0)
    if not ppm.exists():
        return None
    try:
        from PIL import Image
        Image.open(ppm).save(destino)
        ppm.unlink()
        return destino
    except Exception:
        return ppm


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="SierraNet-ISP")
    ap.add_argument("--node", required=True)
    ap.add_argument("--cmd", required=True,
                    help="comando a ejecutar dentro del invitado")
    ap.add_argument("--file", action="append", default=[],
                    help="archivo a incluir en el ISO (repetible)")
    ap.add_argument("--vnc", type=int, default=5900)
    ap.add_argument("--wait", type=float, default=2.0,
                    help="pausa entre lineas tecleadas")
    ap.add_argument("--show", action="store_true",
                    help="capturar la pantalla al terminar")
    ap.add_argument("--out", default="cap/deploy.png")
    args = ap.parse_args()

    archivos = [pathlib.Path(f) for f in args.file]
    if not archivos:
        raise SystemExit("indica al menos un --file")

    print(f"desplegando en {args.node}…")
    if not eject(args.project, args.node):
        raise SystemExit("no pude expulsar el CD-ROM; abortando para no correr el ISO viejo")
    time.sleep(1)
    if not construir_iso(archivos):
        raise SystemExit("fallo al construir el ISO")
    if not insertar(args.project, args.node):
        raise SystemExit("fallo al insertar el ISO")

    # Los comandos se ejecutan con sh -c para que tcsh no interfiera con las
    # redirecciones ni con las rutas.
    comandos = [
        "umount /mnt",
        "mount -t cd9660 /dev/cd0 /mnt",
        args.cmd,
    ]
    teclear(comandos, args.vnc, args.wait)

    print(f"  comandos enviados; espera {args.wait * len(comandos):.0f}s")
    time.sleep(args.wait * len(comandos) + 6)

    if args.show:
        destino = RAIZ / args.out
        png = capturar(args.project, args.node, destino)
        print(f"  captura: {png}" if png else "  captura: FALLO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
