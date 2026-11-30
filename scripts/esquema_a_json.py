"""Convierte ESQUEMA.md en esquema.json.

ESQUEMA.md es la única fuente de verdad. Este script la lee y produce el JSON
que consumen los generadores. Es determinista: el mismo .md da siempre el mismo
.json, y el JSON guarda el md5 del .md para detectar que alguien editó uno sin
regenerar el otro.

USO
  python -I scripts/esquema_a_json.py                # genera esquema.json
  python -I scripts/esquema_a_json.py --check        # falla si diverge
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
MD = RAIZ / "ESQUEMA.md"
JSON = RAIZ / "esquema.json"


def limpiar_celda(s: str) -> str:
    """Quita negritas, backticks y espacios de una celda Markdown."""
    s = s.replace("**", "").replace("`", "")
    return s.strip()


def _filas(bloque: list[str]) -> list[dict]:
    """Convierte las líneas de una tabla en una lista de diccionarios."""
    filas = []
    cabecera = None
    for linea in bloque:
        if not linea.startswith("|"):
            continue
        celdas = [limpiar_celda(c) for c in linea.strip().strip("|").split("|")]
        if all(set(c) <= set("-: ") and c for c in celdas):
            continue  # separador |---|---|
        if cabecera is None:
            cabecera = celdas
            continue
        if len(celdas) != len(cabecera):
            continue
        filas.append(dict(zip(cabecera, celdas)))
    return filas


def tablas(md: str) -> dict[str, list[dict]]:
    """Devuelve {número de sección: [filas]} de todas las tablas del .md."""
    salida: dict[str, list[dict]] = {}
    actual = None
    buffer: list[str] = []

    def cerrar():
        if actual is not None and buffer:
            salida[actual] = _filas(buffer)

    for linea in md.splitlines():
        m = re.match(r"^##\s+(\d+)\.", linea)
        if m:
            cerrar()
            actual = m.group(1)
            buffer = []
            continue
        if actual is not None and linea.startswith("|"):
            buffer.append(linea)
        elif actual is not None and buffer and not linea.startswith("|"):
            cerrar()
            buffer = []
            actual = None
    cerrar()
    return salida


def _int(v: str) -> int | None:
    v = v.strip()
    return int(v) if v.isdigit() else None


def _guion(v: str) -> str | None:
    v = v.strip()
    return None if v in ("-", "") else v


def parsear(md: str) -> dict:
    t = tablas(md)

    subredes = [
        {
            "zona": r["Zona"],
            "vlan": _int(r["VLAN"]),
            "cidr": f'{r["CIDR"]}/{r["Prefijo"]}',
            "ip": r["IP pfSense"],
            "prefijo": _int(r["Prefijo"]),
            "gw_nombre": _guion(r["Gateway nombre"]),
            "gw_ip": _guion(r["Gateway IP"]),
            "if_logica": r["Interfaz lógica"],
            "if_fisica": r["Interfaz física"],
            "pool_desde": _guion(r["Pool desde"]),
            "pool_hasta": _guion(r["Pool hasta"]),
            # Opcionales: las tablas antiguas no las tenian. Sin ellas el
            # generador derivaba el descr y el grupo de forma implicita.
            "descr": _guion(r.get("Descr", "-")),
            "grupo": _guion(r.get("Grupo", "-")),
        }
        for r in t.get("2", [])
    ]

    nodos = [
        {
            "nombre": r["Nombre"],
            "tipo": r["Tipo"],
            "vcpu": _int(r["vCPU"]),
            "ram_mb": _int(r["RAM MB"]),
            "adaptadores": _int(r["Adaptadores"]),
            "mac": _guion(r["MAC"]),
        }
        for r in t.get("3", [])
    ]

    switch = [
        {
            "puerto": r["Puerto"],
            "modo": r["Modo"],
            "vlan": _int(r["VLAN"]),
            "nodo": r["Nodo"],
        }
        for r in t.get("4", [])
    ]

    clientes = [
        {
            "host": r["Host"],
            "ip": r["IP"],
            "mac": r["MAC"],
            "plan": r["Plan"],
            "limiter": r["Limiter"],
            "puerto": r["Puerto"],
            "vlan": _int(r["VLAN"]),
        }
        for r in t.get("5", [])
    ]

    limiters = [
        {
            "nombre": r["Nombre"],
            "mbps": _int(r["Mbps"]),
            "cola": _int(r["Cola"]),
            "clientes": [c.strip() for c in r["Clientes"].split(",") if c.strip()],
        }
        for r in t.get("6", [])
    ]

    reglas = [
        {
            "orden": _int(r["Orden"]),
            "interfaz": r["Interfaz"],
            "accion": r["Accion"],
            "proto": r["Proto"],
            "origen": r["Origen"],
            "destino": r["Destino"],
            "puerto_destino": _int(r["Puerto destino"]),
            "descr": r["Descr"],
        }
        for r in t.get("7", [])
    ]

    credenciales = [
        {"sistema": r["Sistema"], "usuario": r["Usuario"], "contrasena": r["Contrasena"]}
        for r in t.get("8", [])
    ]

    dns = [
        {"servicio": r["Servicio"], "maquina": r["Maquina"], "puerto": r["Puerto"], "bind": r["Bind"]}
        for r in t.get("9", [])
    ]

    idents = {r["Concepto"]: r["Valor"] for r in t.get("1", [])}

    return {
        "md5": md5_texto(md),
        "identificadores": idents,
        "subredes": subredes,
        "nodos": nodos,
        "switch": switch,
        "clientes": clientes,
        "limiters": limiters,
        "reglas": reglas,
        "credenciales": credenciales,
        "dns": dns,
    }


def md5_texto(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", default=str(MD))
    ap.add_argument("--out", default=str(JSON))
    ap.add_argument("--check", action="store_true",
                    help="no escribe: falla si el JSON de disco no coincide")
    a = ap.parse_args()

    md = pathlib.Path(a.md).read_bytes().decode("utf-8")
    datos = parsear(md)
    texto = json.dumps(datos, indent=1, ensure_ascii=False) + "\n"
    crudo = texto.encode("utf-8")

    if a.check:
        disco = pathlib.Path(a.out)
        if not disco.exists():
            print(f"ROJO: no existe {disco}")
            return 1
        if disco.read_bytes() != crudo:
            print(f"ROJO: {disco} no coincide con {a.md}")
            print("      ejecuta: python -I scripts/esquema_a_json.py")
            return 1
        print("VERDE: esquema.json coincide con ESQUEMA.md")
        return 0

    pathlib.Path(a.out).write_bytes(crudo)
    print(f"esquema.json generado: {a.out}")
    print(f"  subredes   : {len(datos['subredes'])}")
    print(f"  nodos      : {len(datos['nodos'])}")
    print(f"  clientes   : {len(datos['clientes'])}")
    print(f"  limiters   : {len(datos['limiters'])}")
    print(f"  reglas     : {len(datos['reglas'])}")
    print(f"  md5 del .md: {datos['md5']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
