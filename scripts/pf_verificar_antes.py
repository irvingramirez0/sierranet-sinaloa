"""Valida el config.xml antes de aplicarlo: forma, valores y caracteres fragiles.

POR QUE EXISTE
  El 29-nov el XML del host estaba bien (<item>GW_ISPA|1|</item>) pero el
  archivo que llegaba al router decia <item>GW_ISPA1I</item>. Cada diagnostico
  hecho sobre el archivo dañado era falso y costo horas.

  Este validador se ejecuta SIEMPRE antes de aplicar y comprueba:
    1. Que el XML es bien formado y la raiz es <pfsense>.
    2. Que las secciones obligatorias existen (interfaces, filter, system).
    3. Que los <item> de gateway_group llevan los DOS separadores '|'
       (gwlb.inc:1274 hace explode("|", $item)).
    4. Que no hay caracteres que sobreviven mal a una copia por consola
       (por eso se recomienda ISO + md5).
    5. Que los pipes de dummynet tienen name/number/enabled/bandwidth.
    6. Que cada regla con dnpipe apunta a un pipe declarado.
    7. Que el gateway de cada interfaz es un NOMBRE declarado, no una IP
       (gwlb.inc:1565 compara con $gateway['name']).
    8. Que existe <defaultgw4>: sin el no hay ruta por defecto.

USO
  python -I scripts/pf_verificar_antes.py configs/pfsense/pfsense-v2.xml
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml")
    a = ap.parse_args()

    p = Path(a.xml)
    if not p.exists():
        print(f"FALLA  no existe {p}")
        return 2

    raw = p.read_bytes()
    print(f"ARCHIVO {p.name}")
    print(f"  bytes : {len(raw)}")
    print(f"  md5   : {hashlib.md5(raw).hexdigest()}")

    # 1. forma
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        print(f"FALLA  XML mal formado: {e}")
        return 1
    if root.tag != "pfsense":
        print(f"FALLA  la raiz es <{root.tag}>, se esperaba <pfsense>")
        return 1
    print("  OK    XML bien formado, raiz <pfsense>")

    fallos = []

    # 2. secciones obligatorias
    for sec in ("system", "interfaces", "filter"):
        if root.find(sec) is None:
            fallos.append(f"falta la seccion <{sec}>")
    if root.find("./system/user/bcrypt-hash") is None:
        fallos.append("falta el usuario con bcrypt-hash: no se podria entrar")

    # 3. items de gateway_group
    for gg in root.findall("./gateways/gateway_group"):
        nombre = gg.findtext("name", "?")
        for it in gg.findall("item"):
            texto = (it.text or "")
            if len(it) > 0:
                fallos.append(f"{nombre}: <item> tiene hijos; debe ser texto GW|nivel|")
            elif texto.count("|") != 2:
                fallos.append(f"{nombre}: <item>{texto}</item> no tiene dos '|' "
                              "(gwlb.inc:1274 hace explode)")

    # 4. caracteres fragiles en valores que pfSense usa como identificadores
    fragiles = {"|": "separador de gateway_group",
                "&": "requiere escapado XML",
                '"': "comilla doble"}
    for etiqueta in ("name", "descr", "hostname"):
        for nodo in root.iter(etiqueta):
            texto = nodo.text or ""
            for ch, motivo in fragiles.items():
                if ch == "&":
                    continue  # ElementTree ya lo escapa y lo devuelve desescapado
                if ch in texto:
                    fallos.append(f"<{etiqueta}>{texto}</{etiqueta}> contiene "
                                  f"{ch!r} ({motivo})")

    # 5. pipes: 'queue' es listtag, asi que un <queue> por limiter
    pipes = root.findall("./dnshaper/queue")
    nombres = []
    for pipe in pipes:
        n = pipe.findtext("name") or ""
        nombres.append(n)
        if pipe.find("pipe") is not None:
            fallos.append(f"limiter {n or '?'}: <queue><pipe> anidado; "
                          "'pipe' es listtag y rompe read_dummynet_config()")
        for campo in ("number", "enabled"):
            if not (pipe.findtext(campo) or "").strip():
                fallos.append(f"limiter {n or '?'}: sin <{campo}>")
        bw = pipe.find("./bandwidth/item")
        if bw is None or not (bw.findtext("bw") or "").strip():
            fallos.append(f"limiter {n or '?'}: sin <bandwidth><item><bw>")
        elif not (bw.findtext("bwscale") or "").strip():
            fallos.append(f"limiter {n or '?'}: sin bwscale (Mb)")

    # 6. dnpipe de las reglas
    for r in root.findall("./filter/rule"):
        dnp = (r.findtext("dnpipe") or "").strip()
        if dnp and dnp not in nombres:
            fallos.append(f"regla {r.findtext('descr','?')}: dnpipe={dnp} "
                          "no existe entre los pipes")

    # 7. El gateway de cada interfaz debe ser un NOMBRE declarado, no una IP.
    #    pfSense compara con $gateway['name'] (gwlb.inc:1565); con una IP no
    #    encuentra el gateway y la interfaz queda sin ruta por defecto.
    nombres_gw = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    for i in root.findall("./interfaces/*"):
        gw = i.findtext("gateway")
        if gw and gw not in nombres_gw:
            fallos.append(
                f"interfaz {i.tag}: <gateway>{gw}</gateway> no es un nombre "
                f"declarado ({sorted(nombres_gw)})")

    # 8. Sin defaultgw4 no hay ruta por defecto.
    gws = root.find("gateways")
    if gws is not None and gws.find("defaultgw4") is None and gws.find("defaultgw") is None:
        fallos.append("falta <defaultgw4> en <gateways>")

    if fallos:
        print(f"\n{len(fallos)} FALLOS:")
        for f in fallos:
            print(f"  FALLA  {f}")
        return 1

    print("  OK    todas las comprobaciones previas")
    print(f"\nLISTO para aplicar ({len(pipes)} pipes, "
          f"{len(root.findall('./filter/rule'))} reglas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
