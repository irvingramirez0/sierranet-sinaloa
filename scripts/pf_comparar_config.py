"""Compara el config.xml del host con el que tiene pfSense dentro del router.

POR QUE EXISTE
  Diagnosticar sobre una captura de pantalla truncada produce conclusiones
  falsas (paso el 29-nov: se "vio" que <bandwidth> estaba dentro de
  <description> y era falso: era el eco de la consola cortando lineas).

COMO FUNCIONA
  pfSense no tiene salida hacia el host, pero si puede ESCRIBIR en el ISO...
  no: un CD es de solo lectura. Se usa el disco del invitado: se copia el
  config a un fichero conocido y se lee por el monitor QEMU con
  `pmemsave`/`memsave` no sirve para FS. La via realista es:
    - montar un ISO con un script que deje el config listo,
    - o comparar por md5 dentro del invitado y devolver solo 32 caracteres.

  Se usa lo segundo: el md5 cabe en una linea corta y no se trunca.

USO
  python -I scripts/pf_comparar_config.py --config configs/pfsense/pfsense-v2.xml
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from canal import Canal  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()

    p = pathlib.Path(a.config)
    h = hashlib.md5(p.read_bytes()).hexdigest()
    print(f"host : {h}  ({p.stat().st_size} bytes)")

    c = Canal("PFSENSE")
    # La salida del md5 son 32 caracteres: cabe en una linea sin truncarse.
    c.shell(f'md5 {p.name}', pausa=0.55, espera=2.5) if False else None
    c.shell("md5 /cf/conf/config.xml", pausa=0.55, espera=2.5)
    destino = c.captura("cap/v2/comparar.png")
    print(f"captura: {destino}")
    print("Comprueba que el md5 del router coincide con el del host.")
    print("Si NO coincide, el archivo del router no es el nuestro: cualquier")
    print("diagnostico sacado de el seria falso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
