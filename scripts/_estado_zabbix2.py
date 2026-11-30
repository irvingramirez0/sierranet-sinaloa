#!/usr/bin/env python3
"""Foto precisa: nextcheck/state reales (output extend) y detalle de PFSENSE."""
import json, os, urllib.request

URL = os.environ.get("ZBX_URL", "http://127.0.0.1:28080/api_jsonrpc.php")
USER = os.environ.get("ZBX_USER", "Admin")
PASS = os.environ.get("ZBX_PASS", "zabbix")


def call(method, params, auth=None):
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    if auth:
        payload["auth"] = auth
    req = urllib.request.Request(
        URL, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json-rpc"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read())
    if "error" in d:
        raise RuntimeError(f"{method}: {d['error']}")
    return d["result"]


tok = call("user.login", {"username": USER, "password": PASS})

hosts = {h["host"]: h["hostid"] for h in call("host.get", {"output": ["hostid", "host"]}, tok)}
pf = hosts.get("PFSENSE")

print("== ITEMS DE PFSENSE ==")
items = call("item.get", {"output": ["itemid", "name", "key_", "type", "value_type", "state", "error",
                                     "lastclock", "lastvalue", "templateid"],
                          "hostids": [pf]}, tok)
print(f"total={len(items)}")
nak = [i for i in items if "nextcheck" not in i]
print("  items sin campo nextcheck en esta respuesta:", len(nak))
for i in sorted(items, key=lambda x: x["key_"]):
    lc = i["lastclock"][:10] if i["lastclock"] not in ("0", "") else "NUNCA"
    tpl = "tpl" if i.get("templateid") not in (None, "0") else "host"
    err = (i.get("error") or "")
    print(f"  t={i['type']:<2} {tpl} state={i['state']} last={lc:<11} {i['key_'][:44]:<44} "
          f"val={str(i.get('lastvalue'))[:24]:<24} {'ERR:' + err[:60] if err else ''}")

print("\n== DISCOVERY DE PFSENSE ==")
for d in call("discoveryrule.get", {"output": ["itemid", "name", "key_", "type", "state", "lastclock", "error", "delay"], "hostids": [pf]}, tok):
    lc = d["lastclock"][:10] if d["lastclock"] not in ("0", "") else "NUNCA"
    print(f"  type={d['type']} state={d['state']} last={lc:<11} delay={d.get('delay')} "
          f"err={(d.get('error') or '')[:80]} {d['key_'][:60]}")

print("\n== CONTEO GLOBAL nextcheck / lastclock ==")
allit = call("item.get", {"output": ["itemid", "lastclock", "state", "type", "hostid", "error", "templateid"], "limit": 5000}, tok)
never = [i for i in allit if i["lastclock"] in ("0", "")]
print(f"  total={len(allit)}  nunca_con_dato={len(never)}  con_dato={len(allit) - len(never)}")
print("  nunca_con_dato por tipo:", {t: sum(1 for i in never if i["type"] == t) for t in sorted(set(i["type"] for i in never))})
print("  en state=1 (no soportado/error de config):", sum(1 for i in allit if i["state"] == "1"))
print("  con campo error no vacio:", sum(1 for i in allit if (i.get("error") or "").strip()))

print("\n== INTERFACES DESCUBIERTAS (items por interfaz de PFSENSE) ==")
ifd = [i for i in items if "net.if" in i["key_"] or "ifHC" in i["key_"] or "ifAdmin" in i["key_"]]
print(f"  items de interfaz: {len(ifd)}")
for i in ifd[:12]:
    print(f"    {i['key_'][:70]} val={str(i.get('lastvalue'))[:20]}")

print("\n== HOST.SNMP / WAN / WALK ==")
for i in items:
    k = i["key_"].lower()
    if "walk" in k or "discovery" in k or "available" in k:
        lc = i["lastclock"][:10] if i["lastclock"] not in ("0", "") else "NUNCA"
        print(f"  {i['key_'][:70]:<70} type={i['type']} state={i['state']} last={lc}")
