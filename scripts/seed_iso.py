"""Genera un ISO NoCloud (volume label 'cidata') con user-data + meta-data.

Uso:
  python scripts\\seed_iso.py --user-data configs\\cloudinit\\user-data-servicios.yaml --out gns3\\images\\seed-servicios.iso

Requiere pycdlib (se instala solo si falta).
"""
import argparse
import pathlib
import subprocess
import sys

META_DEFAULT = """instance-id: sierranet-001
local-hostname: {hostname}
"""


def ensure_pycdlib():
    try:
        import pycdlib  # noqa: F401
        return True
    except ImportError:
        print("instalando pycdlib...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "pycdlib"], check=True)
        return True


def infer_hostname(out_path: pathlib.Path) -> str:
    stem = out_path.stem  # e.g. seed-servicios
    return stem.replace("seed-", "sierra-") if stem.startswith("seed-") else stem


def build_iso(user_data: pathlib.Path, out_path: pathlib.Path, meta_data: pathlib.Path | None) -> int:
    import pycdlib

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()

    if meta_data and meta_data.exists():
        meta_text = meta_data.read_text(encoding="utf-8")
    else:
        meta_text = META_DEFAULT.format(hostname=infer_hostname(out_path))

    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, vol_ident="cidata", joliet=3, rock_ridge="1.09")

    ud = user_data.read_bytes()
    md = meta_text.encode("utf-8")
    iso.add_fp(_fp(ud), len(ud), "/USERDATA.;1", rr_name="user-data", joliet_path="/user-data")
    iso.add_fp(_fp(md), len(md), "/METADATA.;1", rr_name="meta-data", joliet_path="/meta-data")
    # NoCloud busca también los nombres en mayúsculas
    iso.add_fp(_fp(b"version: 2\n"), 11, "/VERSION.;1", rr_name="version", joliet_path="/version")

    iso.write(str(out_path))
    iso.close()
    return out_path.stat().st_size


def _fp(data: bytes):
    import io
    return io.BytesIO(data)


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera ISO NoCloud para cloud-init")
    ap.add_argument("--user-data", required=True, help="Ruta al YAML user-data")
    ap.add_argument("--out", required=True, help="Ruta del ISO de salida")
    ap.add_argument("--meta-data", default=None, help="YAML meta-data opcional")
    args = ap.parse_args()

    user_data = pathlib.Path(args.user_data)
    if not user_data.exists():
        print(f"ERROR: no existe {user_data}", file=sys.stderr)
        return 2
    out_path = pathlib.Path(args.out)
    meta = pathlib.Path(args.meta_data) if args.meta_data else None

    ensure_pycdlib()
    size = build_iso(user_data, out_path, meta)
    print(f"ok {out_path} {size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
