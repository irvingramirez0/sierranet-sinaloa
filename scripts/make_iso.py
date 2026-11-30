"""Crea un ISO con los archivos indicados, para montarlo como CD-ROM en un nodo.

Motivo: pfSense no tiene salida a Internet ni un hipervisor compartido con el
host, asi que la unica via para meter un script dentro es un CD-ROM virtual.
Los scripts seed_iso.py existentes generan ISOs NoCloud con nombres fijos
(user-data/meta-data); este es el generico: conserva el nombre de cada archivo.

USO
  python -I scripts\\make_iso.py --out gns3\\images\\pfsense-v2.iso ^
      configs\\pfsense\\pfsense-v2.xml (via pf_apply_config.py)

VERIFICACION EN pfSense
  mount -t cd9660 /dev/cd0 /mnt/cd
  ls /mnt/cd
  python -I scripts/pf_apply_config.py --config configs/pfsense/pfsense-v2.xml --apply
"""
from __future__ import annotations

import argparse
import io
import pathlib
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="ISO de salida")
    ap.add_argument("--label", default="SIERRANET", help="Etiqueta del volumen")
    ap.add_argument("files", nargs="+", help="Archivos a incluir (se usa el nombre base)")
    args = ap.parse_args()

    try:
        import pycdlib
    except ImportError:
        raise SystemExit("falta pycdlib: pip install pycdlib")

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()

    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, vol_ident=args.label, joliet=3, rock_ridge="1.09")

    for f in args.files:
        p = pathlib.Path(f)
        if not p.is_file():
            raise SystemExit(f"no existe: {p}")
        data = p.read_bytes()
        base = p.name
        # ISO9660 nivel 1 solo admite A-Z, 0-9 y _. Los nombres reales se
        # exponen via Rock Ridge y Joliet, que es lo que ve Linux al montar.
        simple = base.upper().replace('.', '_').replace('-', '_')
        iso_path = f"/{simple};1"
        iso.add_fp(io.BytesIO(data), len(data), iso_path,
                   rr_name=base, joliet_path=f"/{base}")
        print(f"  + {base} ({len(data)} bytes)")

    iso.write(str(out))
    iso.close()
    print(f"ISO creado: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
