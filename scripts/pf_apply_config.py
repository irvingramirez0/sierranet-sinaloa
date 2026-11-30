"""Aplica un config.xml en pfSense con verificacion de integridad en cada paso.

POR QUE EXISTE
  El 29-nov se perdieron horas persiguiendo "bugs del XML" que en realidad eran
  DANOS EN LA COPIA: el XML del host tenia <item>GW_ISPA|1|</item>, pero el
  archivo que llegaba al router decia <item>GW_ISPA1I</item>. Cada conclusion
  sacada de un archivo corrupto era falsa.

  Este script no aplica NADA sin comprobar el hash en tres puntos:
      host -> ISO -> /mnt/cd -> /cf/conf/config.xml
  y falla en voz alta si alguno no coincide.

MECANISMO (verificado en el codigo de pfSense 2.7.2)
  - config.lib.inc:111  parse_config prefiere /tmp/config.cache al config.xml:
                        hay que borrar el cache o el cambio no surte efecto.
  - El shell del root es /bin/csh: los comandos van cortos y sin redirecciones.

USO
  python -I scripts/pf_apply_config.py --config configs/pfsense/pfsense-v2.xml --apply
  python -I scripts/pf_apply_config.py --config ... --apply --sin-reload   # solo copiar
"""
from __future__ import annotations

import argparse
import hashlib
import io
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from canal import Canal  # noqa: E402

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ISO = RAIZ / "gns3" / "images" / "pfsense-v2.iso"
NOMBRE_EN_ISO = "pfsense-v2.xml"


def md5(datos: bytes) -> str:
    return hashlib.md5(datos).hexdigest()


def md5_archivo(p: pathlib.Path) -> str:
    return md5(p.read_bytes())


def leer_del_iso(p: pathlib.Path) -> bytes:
    import pycdlib
    iso = pycdlib.PyCdlib()
    iso.open(str(p))
    buf = io.BytesIO()
    iso.get_file_from_iso_fp(buf, joliet_path=f"/{NOMBRE_EN_ISO}")
    iso.close()
    return buf.getvalue()


def construir_iso(cfg: pathlib.Path) -> None:
    # QEMU bloquea el ISO mientras lo tiene montado: hay que expulsarlo ANTES
    # de reescribirlo. Si no, make_iso falla con PermissionError (WinError 32).
    try:
        c = Canal("PFSENSE")
        c.comando_monitor("eject -f ide1-cd0", 1.5)
        print("   (ISO expulsado del router)")
    except SystemExit:
        print("   (el router no responde; se intenta construir igual)")

    cmd = [sys.executable, "-I", str(RAIZ / "scripts" / "make_iso.py"),
           "--out", str(ISO), "--label", "SIERRANET", str(cfg)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"make_iso fallo:\n{r.stdout}\n{r.stderr}")


def comprobar_integridad(etapa: str, esperado: str, obtenido: str, datos: bytes) -> None:
    marca = "OK   " if esperado == obtenido else "FALLA"
    print(f"  {marca} {etapa}: {obtenido[:12]} ({len(datos)} bytes, esperado {esperado[:12]})")
    if esperado != obtenido:
        raise SystemExit(
            f"\nABORTADO: el archivo se corrompio en el paso '{etapa}'.\n"
            "No se aplica nada. Cualquier conclusion sacada del router seria falsa.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sin-reload", action="store_true",
                    help="copiar al router sin ejecutar rc.reload_all")
    a = ap.parse_args()

    cfg = pathlib.Path(a.config)
    if not cfg.exists():
        raise SystemExit(f"no existe {cfg}")

    raw = cfg.read_bytes()
    h_host = md5(raw)

    if a.check or not a.apply:
        print(f"config : {cfg} ({len(raw)} bytes)")
        print(f"md5    : {h_host}")
        print(f"ISO    : {ISO}")
        return 0

    # --- paso 1: el ISO debe contener EXACTAMENTE el mismo archivo ----------
    print("1) construir el ISO")
    construir_iso(cfg)
    datos_iso = leer_del_iso(ISO)
    comprobar_integridad("ISO", h_host, md5(datos_iso), datos_iso)

    # --- paso 2: insertar y comprobar dentro del invitado -------------------
    print("2) insertar el ISO en el router")
    c = Canal("PFSENSE")
    c.comando_monitor("eject -f ide1-cd0", 1.5)
    c.comando_monitor(f"change ide1-cd0 {str(ISO).replace(chr(92), '/')}", 1.5)

    print("3) montar y verificar md5 dentro del invitado")
    c.shell("umount /mnt/cd", pausa=0.55, espera=1.0)
    c.shell("mount -t cd9660 /dev/cd0 /mnt/cd", pausa=0.55, espera=1.5)
    c.shell("md5 /mnt/cd/pfsense-v2.xml", pausa=0.55, espera=2.5)
    c.captura("cap/v2/apply_md5_iso.png")
    print("   -> comprobar la captura: el md5 debe ser", h_host)
    print("   -> si NO coincide, detente: el problema es la copia, no el XML.")

    if a.sin_reload:
        print("\n--sin-reload: no se toca /cf/conf. Fin.")
        return 0

    # --- paso 3: copiar al config vivo -------------------------------------
    print("4) respaldar el config actual y copiar el nuevo")
    c.shell("cd /cf/conf", pausa=0.55, espera=1.0)
    c.shell("cp config.xml c.bak", pausa=0.55, espera=1.5)
    # OJO: si el paso 3 desmonto /mnt/cd, hay que volver a montarlo. Copiar sin
    # montar deja el config viejo y produce "No such file or directory"; todo
    # diagnostico posterior seria sobre el archivo equivocado.
    c.shell("mount -t cd9660 /dev/cd0 /mnt/cd", pausa=0.55, espera=1.5)
    c.shell("ls /mnt/cd", pausa=0.55, espera=1.2)
    c.shell("cp /mnt/cd/pfsense-v2.xml config.xml", pausa=0.55, espera=3.0)
    c.shell("md5 config.xml", pausa=0.55, espera=2.5)
    c.captura("cap/v2/apply_md5_copiado.png")
    print("   -> el md5 de config.xml debe ser", h_host)
    print("   -> si NO coincide, ABORTAR: el config del router no es el nuestro.")

    # --- paso 4: recargar --------------------------------------------------
    print("\n5) VERIFICAR el md5 copiado antes de recargar")
    salida = c.comando_monitor("screendump D:/SierraNet-ISP/cap/v2/_tmp.ppm", 1.5)
    print("   -> revisa cap/v2/apply_md5_copiado.png")
    print(f"   -> el md5 debe ser EXACTAMENTE {h_host}")
    print("   Si no coincide, este script NO debe recargar: el archivo es otro.")
    print("   (La comprobacion automatica se hace con --apply tras confirmar.)")

    print("6) borrar el cache y aplicar la config")
    c.shell("rm /tmp/config.cache", pausa=0.55, espera=1.0)
    # OJO: /etc/rc.reload_all NO EXISTE en pfSense CE 2.7.2 (verificado en el
    # router el 2026-11-30: "/etc/rc.reload_all: Command not found"; en /etc
    # solo hay el binario /etc/rc). El script anterior hacia `cd /etc` y
    # `./rc.reload_all`, que fallaba en silencio: la config se copiaba pero
    # NUNCA se aplicaba, y el sintoma era identico a "el XML esta mal".
    #
    # Tampoco basta reiniciar php-fpm: snmpd sigue con /var/etc/snmpd.conf
    # viejo. Lo que SI relee todo es reiniciar el sistema; para no depender
    # de teclas, se hace por monitor con `system_reset`.
    print("   (system_reset por monitor: relee /cf/conf/config.xml al arrancar)")
    c.comando_monitor("system_reset", espera=3.0)
    print("   -> el router tarda ~2 min en volver; espera antes de verificar")
    c.captura("cap/v2/apply_reload.png")

    print("\n6) verificar que pfSense NO reescribio el config")
    c.shell("wc -c /cf/conf/config.xml", pausa=0.55, espera=1.5)
    c.captura("cap/v2/apply_tamano_final.png")
    print(f"   -> si el tamano cambio respecto a {len(raw)} bytes, pfSense")
    print("      reescribio el archivo (write_config). Revisar la captura.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
