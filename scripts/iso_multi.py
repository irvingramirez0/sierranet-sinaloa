"""Construye un ISO con varios archivos (para pfSense y el appliance Zabbix)."""
import sys
import io
import pathlib
import pycdlib


def add_file(iso, src: pathlib.Path, name: str):
    data = src.read_bytes()
    # ISO9660 clásico: solo A-Z, 0-9 y _; se usa el nombre en mayúsculas con _.
    iso_name = name.upper().replace('-', '_').replace('.', '_')
    iso.add_fp(io.BytesIO(data), len(data), "/" + iso_name + ".;1",
               rr_name=name, joliet_path="/" + name)


def main() -> int:
    out = pathlib.Path(sys.argv[1])
    files = [pathlib.Path(p) for p in sys.argv[2:]]
    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, vol_ident="SIERRANET", joliet=3, rock_ridge="1.09")
    for f in files:
        if not f.exists():
            print(f"FALTA {f}")
            return 2
        add_file(iso, f, f.name)
    iso.write(str(out))
    iso.close()
    print(f"ok {out} ({out.stat().st_size} bytes, {len(files)} archivos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
