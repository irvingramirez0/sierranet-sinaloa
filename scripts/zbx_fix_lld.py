#!/usr/bin/env python3
"""Arregla la monitorizacion por interfaz de PFSENSE en Zabbix. Idempotente.

LOS DOS BUGS (verificados el 2026-11-30, no son teoria)

  1. Los 4 items walk[] tienen history='0' y trends='0' en la plantilla.
     Un item SNMP walk con history=0 NUNCA se ejecuta: el poller lo ignora
     en silencio (lastclock se queda en 0, state=0, error='' — no hay pista).
     Prueba controlada, mismo host, mismo delay=15s, mismo OID:
        walk con history=0   -> lc=NUNCA durante 50s
        walk con history=1h  -> lc=1796057214 a los 30s, val='.1.3.6.1.2.1.2.2.1.8.1 = INTEGER: 2'
     Y el resto de items SNMP *get* del mismo host si ejecutan, por eso el
     sintoma parecia "solo los walks estan rotos".

  2. La regla LLD mezclaba los dos mecanismos de descubrimiento:
        snmp_oid = discovery[{#IFDESCR},OID,...]   (Zabbix hace el walk solo)
     +  preprocesamiento "SNMP walk to JSON" (type 29), que espera la salida
        CRUDA del walk, no el JSON que produce discovery[].
     Resultado: "Preprocessing failed ... 1. Failed: invalid OID format",
     state=1, y los 26 prototipos no generan NADA.
     Se deja solo el mecanismo del preprocesamiento (el de la plantilla oficial):
     snmp_oid = walk[<los 6 OIDs que el propio preprocesamiento declara>].

USO
  python -I scripts/zbx_fix_lld.py           # aplica
  python -I scripts/zbx_fix_lld.py --check   # solo muestra
"""
import json
import os
import sys
import time
import urllib.request

URL = os.environ.get("ZBX_URL", "http://127.0.0.1:28080/api_jsonrpc.php")
USER = os.environ.get("ZBX_USER", "Admin")
PASS = os.environ.get("ZBX_PASS", "zabbix")

PLANTILLA = "10515"
REGLA_LLD = "40138"
WALKS = ["49917", "49918", "49919", "49920"]

# Los 6 OIDs que declara el paso "SNMP walk to JSON" de la regla, en su orden.
OIDS = [
    "1.3.6.1.2.1.2.2.1.8",      # {#IFOPERSTATUS}
    "1.3.6.1.2.1.2.2.1.7",      # {#IFADMINSTATUS}
    "1.3.6.1.2.1.31.1.1.1.18",  # {#IFALIAS}
    "1.3.6.1.2.1.31.1.1.1.1",   # {#IFNAME}
    "1.3.6.1.2.1.2.2.1.2",      # {#IFDESCR}
    "1.3.6.1.2.1.2.2.1.3",      # {#IFTYPE}
]
OID_LLD = "walk[" + ",".join(OIDS) + "]"


def call(method, params, auth=None):
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    if auth:
        payload["auth"] = auth
    req = urllib.request.Request(
        URL, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json-rpc"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read())
    if "error" in d:
        raise RuntimeError(f"{method}: {d['error']}")
    return d["result"]


def main() -> int:
    solo_ver = "--check" in sys.argv
    tok = call("user.login", {"username": USER, "password": PASS})

    # --- estado actual ---------------------------------------------------
    print("== ESTADO ANTES ==")
    d = call("discoveryrule.get", {"output": ["itemid", "name", "snmp_oid", "state", "error"],
                                   "itemids": [REGLA_LLD]}, tok)[0]
    print(f"  LLD: {d['snmp_oid'][:80]}...")
    print(f"       state={d['state']} error={d['error'][:80]!r}")

    ws = call("item.get", {"output": ["itemid", "key_", "history", "trends", "lastclock"],
                           "itemids": WALKS}, tok)
    for w in ws:
        lc = w.get("lastclock") or "0"
        print(f"  walk {w['key_']:<26} history={w['history']:<6} trends={w['trends']:<4} "
              f"lc={'NUNCA' if lc == '0' else lc}")

    if solo_ver:
        print("\n--check: no se cambia nada.")
        return 0

    # --- arreglo 1: la regla LLD -----------------------------------------
    print("\n== ARREGLO 1: regla LLD a walk[] (un solo mecanismo) ==")
    if d["snmp_oid"] != OID_LLD:
        call("discoveryrule.update", {"itemid": REGLA_LLD, "snmp_oid": OID_LLD}, tok)
        print("  snmp_oid actualizado a walk[...] con los 6 OIDs del preprocesamiento.")
    else:
        print("  ya estaba correcta.")

    # --- arreglo 2: history de los walks ---------------------------------
    print("\n== ARREGLO 2: history de los 4 walk (sin esto no se ejecutan) ==")
    for w in ws:
        if w["history"] == "0":
            call("item.update", {"itemid": w["itemid"], "history": "7d"}, tok)
            print(f"  {w['key_']:<26} history 0 -> 7d")
        else:
            print(f"  {w['key_']:<26} ya tiene history={w['history']}")

    # --- verificar -------------------------------------------------------
    print("\n== ESPERANDO 150s a que el poller ejecute ==")
    for t in (30, 60, 90, 120, 150):
        time.sleep(30)
        ws = call("item.get", {"output": ["key_", "history", "lastclock", "state"],
                               "itemids": WALKS}, tok)
        viv = sum(1 for w in ws if w.get("lastclock") not in (None, "0"))
        dh = call("discoveryrule.get", {"output": ["state", "error", "lastclock"],
                                        "itemids": ["51458"]}, tok)[0]
        lch = dh.get("lastclock") or "0"
        print(f"  t+{t:>3}s  walks con dato: {viv}/4   "
              f"LLD host: lc={'NUNCA' if lch == '0' else lch} state={dh['state']} "
              f"err={dh.get('error', '')[:60]!r}")
        if viv == 4 and lch != "0" and dh["state"] == "0":
            print("  -> los dos arreglos funcionan.")
            break

    # --- cuantos items por interfaz aparecieron --------------------------
    hid = call("host.get", {"output": ["hostid"], "filter": {"host": ["PFSENSE"]}}, tok)[0]["hostid"]
    items = call("item.get", {"output": ["itemid", "name", "flags", "lastclock"],
                              "hostids": [hid], "limit": 2000}, tok)
    desc = [i for i in items if i["flags"] == "1"]
    con_dato = [i for i in desc if i.get("lastclock") not in (None, "0")]
    print(f"\n== RESULTADO: items por interfaz descubiertos = {len(desc)}, con dato = {len(con_dato)}")
    for i in sorted(desc, key=lambda x: x["name"])[:12]:
        lc = i.get("lastclock") or "0"
        print(f"   {'OK ' if lc != '0' else '-- '}{i['name'][:62]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
