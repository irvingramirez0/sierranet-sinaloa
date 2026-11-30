"""Convierte ESQUEMA.md en esquema.json.

ESQUEMA.md es la única fuente de verdad. Este script la lee y produce el JSON
que consumen los generadores. Es determinista: el mismo .md da siempre el mismo
.json, y el JSON guarda el md5 del .md para detectar que alguien editó uno sin
regenerar el otro.

USO
  python -I scripts/esquema_a_json.py                # genera esquema.json
  python -I scripts/esquema_a_json.py --check        # falla si diverge
  python -I scripts/esquema_a_json.py --exportar     # ademas, regenera
                                                     # ipam.json y reservas.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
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

    # Rangos que ningun host puede usar. verify_ipam los necesita: sin ellos
    # aprueba incluso las IPs CGNAT (verde en falso).
    reservados = [
        {"cidr": r["CIDR"], "motivo": r["Motivo"]}
        for r in t.get("10", [])
    ]

    return {
        "md5": md5_texto(md),
        "reservados": reservados,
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


def _segmento_de_vlan(subredes: list[dict], vlan: int | None) -> dict | None:
    """Subred de la VLAN a la que pertenece un cliente (None si no la hay)."""
    for s in subredes:
        if s["vlan"] == vlan:
            return s
    return None


def exportar(datos: dict, raiz: pathlib.Path) -> None:
    """Escribe los archivos derivados que consumen otros scripts.

    verify_ipam.py lee "dispositivos" y "clientes", y cada uno tiene su forma:

    - "dispositivos" son las interfaces con IP declarada en el esquema: las
      siete de pfSense (una por subred). Si aquí solo se escribiera
      "subredes", ese script se quedaría con cero dispositivos y daría VERDE
      en falso, sin nada que comprobar.
    - Los clientes no se repiten dentro de "dispositivos": verify_ipam une las
      dos listas para buscar IPs duplicadas, y si aparecieran en ambas cada
      cliente se contaría dos veces y se reportaría como duplicado de sí
      mismo. Además check_expected_clients compara cada cliente contra
      "segmento_ip"/"segmento_pfx", que en esquema.json no existen: se derivan
      aquí de la subred de su VLAN.

    ``raiz`` es la carpeta del proyecto: dentro se escriben configs/ipam.json y
    configs/clientes/reservas.csv.
    """
    dispositivos = [
        {
            "device": "PFSENSE",
            "iface": s["if_fisica"],
            "ip": s["ip"],
            "pfx": s["prefijo"],
            "rol": s["zona"],
            "gateway": s["gw_ip"],
        }
        for s in datos["subredes"]
    ]

    clientes = []
    for c in datos["clientes"]:
        sub = _segmento_de_vlan(datos["subredes"], c["vlan"])
        if sub is None:
            # Sin subred, verify_ipam no puede situar al cliente y abortaría
            # con un TypeError al calcular la red. Mejor fallar aquí, donde el
            # mensaje dice qué fila del esquema está mal.
            raise ValueError(
                f'{c["host"]}: su VLAN {c["vlan"]} no existe en la tabla de subredes')
        clientes.append({
            "device": c["host"],
            "ip": c["ip"],
            "mac": c["mac"],
            "plan": c["plan"],
            "limiter": c["limiter"],
            "puerto": c["puerto"],
            "vlan": c["vlan"],
            "segmento_ip": sub["ip"],
            "segmento_pfx": sub["prefijo"],
        })

    ipam = {
        "_leer": "GENERADO desde ESQUEMA.md. No editar a mano.",
        "subredes": datos["subredes"],
        # verify_ipam usa "reservados" para rechazar IPs en CGNAT y demas.
        "reservados": datos.get("reservados", []),
        "dispositivos": dispositivos,
        "clientes": clientes,
        "nodos": datos["nodos"],
        "switch": datos["switch"],
    }
    (raiz / "configs").mkdir(parents=True, exist_ok=True)
    (raiz / "configs" / "ipam.json").write_bytes(
        (json.dumps(ipam, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))

    # El CSV se compone en memoria y se escribe con write_bytes para que salga
    # en LF: abrirlo en modo texto en Windows lo dejaría en CRLF.
    cabecera = ["codigo", "nombre", "plan", "vlan", "ip", "mac"]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cabecera)
    for c in datos["clientes"]:
        w.writerow([c["host"], c["host"], c["plan"], c["vlan"], c["ip"], c["mac"]])
    (raiz / "configs" / "clientes").mkdir(parents=True, exist_ok=True)
    (raiz / "configs" / "clientes" / "reservas.csv").write_bytes(
        buf.getvalue().encode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", default=str(MD))
    ap.add_argument("--out", default=str(JSON))
    ap.add_argument("--check", action="store_true",
                    help="no escribe: falla si el JSON de disco no coincide")
    ap.add_argument("--exportar", action="store_true",
                    help="ademas, escribe ipam.json y reservas.csv")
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
    if a.exportar:
        exportar(datos, RAIZ)
        print("  exportados : configs/ipam.json, configs/clientes/reservas.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
