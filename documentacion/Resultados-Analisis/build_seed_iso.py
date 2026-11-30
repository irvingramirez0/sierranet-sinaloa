"""Añade archivos a una ISO9660 existente conservando su contenido.

Monta la ISO en memoria con pycdlib, añade o reemplaza los archivos indicados
en la raíz del volumen y escribe el resultado. Sirve para inyectar scripts en
las ISOs seed-* que GNS3 monta como CD-ROM en las VMs.

Uso:
  python -I build_seed_iso.py origen.iso destino.iso archivo1.php archivo2.sh
"""
import sys

import pycdlib


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    src, dst, files = sys.argv[1], sys.argv[2], sys.argv[3:]

    iso = pycdlib.PyCdlib()
    iso.open(src)
    for path in files:
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        iso_name = "/" + name.upper()
        try:
            iso.rm_file(iso_path=iso_name)
            print(f"reemplazado {iso_name}")
        except Exception:
            pass
        iso.add_file(path, iso_path=iso_name, rr_name=name)
        print(f"añadido    {iso_name}  <- {path}")
    iso.write(dst)
    iso.close()
    print(f"ISO escrita: {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
