"""Verifica la conectividad y los servicios del laboratorio SierraNet."""
import json, subprocess, sys, urllib.request

BASE = "http://127.0.0.1:3080/v2"

def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode()
        return json.loads(body) if body else {}

def project():
    for p in api("GET", "/projects"):
        if p["name"] == "SierraNet-ISP":
            return p["project_id"]
    raise SystemExit("proyecto no encontrado")

TESTS = [
    ("pfSense activo", lambda pid, n: n["PFSENSE"]["status"] == "started"),
    ("ISP-A activo", lambda pid, n: n["ISP-A"]["status"] == "started"),
    ("ISP-B activo", lambda pid, n: n["ISP-B"]["status"] == "started"),
    ("ISP-C activo", lambda pid, n: n["ISP-C"]["status"] == "started"),
    ("SRV-SERVICIOS activo", lambda pid, n: n["SRV-SERVICIOS"]["status"] == "started"),
    ("SRV-NMS activo", lambda pid, n: n["SRV-NMS"]["status"] == "started"),
]

def main():
    pid = project()
    nodes = {x["name"]: x for x in api("GET", f"/projects/{pid}/nodes")}
    ok = 0
    for name, check in TESTS:
        try:
            r = check(pid, nodes)
        except Exception as e:
            r = False
            print(f"  ERROR {name}: {e}")
        print(f"  {'OK  ' if r else 'FALLA'} {name}")
        ok += bool(r)
    print()
    print(f"{ok}/{len(TESTS)} verificaciones OK")
    return 0 if ok == len(TESTS) else 1

if __name__ == "__main__":
    raise SystemExit(main())
