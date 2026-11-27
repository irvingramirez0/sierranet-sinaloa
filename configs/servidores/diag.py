#!/usr/bin/env python3
"""Diagnostico completo del laboratorio SierraNet."""
import json
import socket
import subprocess
import time
import urllib.request

PFSENSE = "10.10.40.1"


def run(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
        return (r.stdout or r.stderr).strip()
    except Exception as e:
        return f"ERROR {e}"


def ping(host, n=2):
    out = run(f"ping -c {n} -W 2 {host}")
    if "0% packet loss" in out:
        return True, "OK"
    return False, "FALLA"


def port(host, p, t=2):
    try:
        with socket.create_connection((host, p), timeout=t):
            return True
    except Exception:
        return False


print("=" * 58)
print("DIAGNOSTICO SIERRANET —", time.strftime("%Y-%m-%d %H:%M:%S"))
print("=" * 58)

print("\n[1] Interfaces")
print(run("ip -br addr show"))

print("\n[2] Rutas")
print(run("ip route"))

print("\n[3] ARP")
print(run("ip neigh show"))

print("\n[4] Conectividad")
for host in (PFSENSE, "10.10.30.1", "100.64.10.1", "8.8.8.8"):
    ok, msg = ping(host)
    print(f"  {host:16} {msg}")

print("\n[5] Puertos")
for host, p in ((PFSENSE, 443), (PFSENSE, 22), ("127.0.0.1", 8081)):
    print(f"  {host}:{p:<6} {'abierto' if port(host, p) else 'cerrado'}")

print("\n[6] NOC")
try:
    data = json.loads(urllib.request.urlopen("http://127.0.0.1:8081/api/status", timeout=10).read())
    print(f"  timestamp: {data['ts']}")
    print(f"  WANs: " + ", ".join(f"{w['name']}={'UP' if w['up'] else 'DOWN'}" for w in data["wans"]))
    print(f"  Interfaces: " + ", ".join(f"{i['name']}={'UP' if i['up'] else 'DOWN'}" for i in data["interfaces"][:6]))
    print(f"  Alertas: {len(data['alerts'])}")
    for a in data["alerts"][:6]:
        print(f"    [{a['sev']}] {a['msg']}")
except Exception as e:
    print(f"  NOC no responde: {e}")

print("\n[7] Procesos")
print(run("pgrep -af 'noc.py'") or "  NOC no corriendo")

print("\n[8] Servicios instalados")
for svc in ("docker", "bind9", "nginx", "snmpd", "postgresql"):
    print(f"  {svc:12} {run('systemctl is-active ' + svc) or 'unknown'}")

print("\n" + "=" * 58)
print("FIN DEL DIAGNOSTICO")
