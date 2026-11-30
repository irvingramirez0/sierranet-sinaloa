#!/usr/bin/env python3
"""Foto del estado real de Zabbix: hosts, items vivos, problemas, discovery."""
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
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read())
    if "error" in d:
        raise RuntimeError(f"{method}: {d['error']}")
    return d["result"]


tok = call("user.login", {"username": USER, "password": PASS})
print("== VERSION ==", call("apiinfo.version", {}))
print("== TOKEN ==", tok[:8] + "...")

hosts = call("host.get", {"output": ["hostid", "host", "status", "available", "snmp_available", "active_available", "maintenance_status"], "selectInterfaces": ["ip", "main", "type", "available", "error"]}, tok)
print("\n== HOSTS ==", len(hosts))
for h in sorted(hosts, key=lambda x: x["host"]):
    ifaces = ", ".join(f"{i['ip']}(t{i['type']},avail={i.get('available')})" for i in h.get("interfaces", []))
    print(f"  {h['host']:<18} status={h['status']} snmp_avail={h.get('snmp_available')} agent_avail={h.get('active_available')} {ifaces}")

hostids = [h["hostid"] for h in hosts]
items = call("item.get", {"output": ["itemid", "hostid", "name", "key_", "type", "value_type", "state", "error", "lastclock", "nextcheck", "delay"], "hostids": hostids, "limit": 3000}, tok)
alive = [i for i in items if i.get("lastclock") and i["lastclock"] != "0"]
broken = [i for i in items if i.get("state") == "1"]
nowalk = [i for i in items if i.get("nextcheck") in (None, "0")]
print(f"\n== ITEMS == total={len(items)} con_dato={len(alive)} en_error={len(broken)} sin_nextcheck={len(nowalk)}")

by_type = {}
for i in items:
    by_type[i["type"]] = by_type.get(i["type"], 0) + 1
print("  por tipo:", by_type)

print("\n== ITEMS vivos por host ==")
counts = {}
for i in alive:
    counts[i["hostid"]] = counts.get(i["hostid"], 0) + 1
names = {h["hostid"]: h["host"] for h in hosts}
for hid, c in sorted(counts.items(), key=lambda x: -x[1]):
    print(f"  {names.get(hid, hid):<18} {c}")

if broken:
    print("\n== PRIMEROS 8 ITEMS EN ERROR ==")
    for i in broken[:8]:
        print(f"  [{names.get(i['hostid'], i['hostid'])}] {i['name'][:60]} | {i.get('error', '')[:120]}")

probs = call("problem.get", {"output": "extend", "recent": False, "sortfield": ["eventid"], "sortorder": "DESC", "limit": 40}, tok)
print(f"\n== PROBLEMAS ACTIVOS == {len(probs)}")
for p in probs[:15]:
    print(f"  sev={p['severity']} {p['clock']} {p['name'][:90]}")

# discovery rules
try:
    drv = call("discoveryrule.get", {"output": ["itemid", "name", "key_", "type", "state", "lastclock", "nextcheck", "delay", "error"], "hostids": hostids}, tok)
    print(f"\n== REGLAS DE DISCOVERY == {len(drv)}")
    for d in drv:
        print(f"  {d['name'][:55]:<55} type={d['type']} lastclock={d.get('lastclock')} nextcheck={d.get('nextcheck')} state={d.get('state')}")
except Exception as e:
    print("discovery:", e)

# templated items count
try:
    tf = call("item.get", {"output": ["itemid", "flags"], "hostids": hostids, "countOutput": False, "limit": 5000}, tok)
    flags = {}
    for i in tf:
        flags[i["flags"]] = flags.get(i["flags"], 0) + 1
    print("\n== FLAGS (0=normal,1=LLD,2=prototipo) ==", flags)
except Exception as e:
    print("flags:", e)
