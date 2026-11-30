#!/usr/bin/env python3
"""
SierraNet NOC — dashboard funcional sin dependencias externas.
Sirve en el puerto 8081 con las 3 vistas exigidas:
  1. Estado general (interfaces, WANs, servicios)
  2. Mapa de topología
  3. Alertas y métricas
Uso: python3 noc.py
"""
import json
import os
import re
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Zabbix es la fuente de datos real: el NOC no hace ping, lee lo que el
# servidor ya recoge. Se llega a la API por el reenvio de nms_nic.py.
ZBX_URL = os.environ.get("NOC_ZBX_URL", "http://127.0.0.1:28080/api_jsonrpc.php")
ZBX_USER = os.environ.get("NOC_ZBX_USER", "Admin")
ZBX_PASS = os.environ.get("NOC_ZBX_PASS", "zabbix")

PFSENSE = "10.10.30.1"
SERVER = "10.10.40.10"
PORTS = {"pfSense HTTPS": (PFSENSE, 443), "pfSense SSH": (PFSENSE, 22)}
INTERFACES = [
    ("WAN1ISPA", "em2", "100.64.10.2"),
    ("WAN2ISPB", "em3", "100.64.20.2"),
    ("WAN3ISPC", "em4", "100.64.30.2"),
    ("GESTION", "em7", "10.10.30.1"),
    ("VLAN10RES", "em8.10", "10.10.10.1"),
    ("VLAN20NEG", "em8.20", "10.10.20.1"),
    ("VLAN40SRV", "em8.40", "10.10.40.1"),
]
ISP_GATEWAYS = [("ISP-A", "100.64.10.1"), ("ISP-B", "100.64.20.1"), ("ISP-C", "100.64.30.1")]

state = {"history": [], "started": time.time()}


def _cmd_ping(n: int, espera_ms: int, host: str) -> list[str]:
    """Windows usa -n y -w; Linux usa -c y -W. Este script corre en el host."""
    if os.name == "nt":
        return ["ping", "-n", str(n), "-w", str(espera_ms), host]
    return ["ping", "-c", str(n), "-W", str(max(1, espera_ms // 1000)), host]


def ping(host, count=1, timeout=2):
    """Ping sin depender de permisos."""
    try:
        r = subprocess.run(_cmd_ping(count, timeout * 1000, host),
                           capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def port_open(host, port, timeout=2):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def latency(host):
    """Latencia media en ms, o None si no se puede medir."""
    try:
        r = subprocess.run(_cmd_ping(3, 2000, host),
                           capture_output=True, text=True, timeout=15)
        m = re.search(r"(?:Media|Average)\s*=\s*([\d.]+)\s*ms", r.stdout)
        if m:
            return float(m.group(1))
        for line in r.stdout.split("\n"):
            if "rtt min/avg/max" in line or "round-trip" in line:
                return float(line.split("=")[1].split("/")[1])
    except Exception:
        pass
    return None


def zbx(metodo, params, auth=None):
    """Llama a la API JSON-RPC de Zabbix."""
    cuerpo = {"jsonrpc": "2.0", "method": metodo, "params": params, "id": 1}
    if auth:
        cuerpo["auth"] = auth
    req = urllib.request.Request(
        ZBX_URL, data=json.dumps(cuerpo).encode(),
        headers={"Content-Type": "application/json-rpc"})
    return json.loads(urllib.request.urlopen(req, timeout=8).read())


def zbx_sesion():
    """Devuelve (auth, error). Si falla, el NOC lo dice en vez de mentir."""
    try:
        r = zbx("user.login", {"username": ZBX_USER, "password": ZBX_PASS})
        if "result" in r:
            return r["result"], None
        return None, str(r.get("error", {}).get("data", r))
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def collect():
    """Recoge el estado. Zabbix es la fuente; el ping es solo el respaldo.

    El NOC corria en el host y hacia ping a 10.10.30.0/24, que el host no
    alcanza: mostraba todo caido aunque el laboratorio estuviera bien. Ahora
    lee lo que Zabbix ya recoge (hosts, disponibilidad y problemas) y solo si
    la API no responde vuelve al ping, avisando de que lo hace.
    """
    auth, error_zbx = zbx_sesion()
    data = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "uptime_s": int(time.time() - state["started"]),
        "fuente": "zabbix" if auth else "ping (Zabbix no responde)",
        "zbx_error": error_zbx,
        "hosts": [],
        "problemas": [],
        "wans": [],
        "interfaces": [],
        "services": [],
        "local": {"HTTP NOC": True},
        "alerts": [],
    }

    if auth:
        try:
            hs = zbx("host.get", {
                "output": ["host", "name", "status"],
                "selectInterfaces": ["ip"],
                "selectTriggers": ["triggerid", "priority", "value", "description"],
            }, auth)["result"]
            for h in hs:
                trig = h.get("triggers", [])
                activos = [t for t in trig if str(t.get("value")) == "1"]
                data["hosts"].append({
                    "host": h.get("host"),
                    "ip": (h.get("interfaces") or [{}])[0].get("ip", "—"),
                    "habilitado": str(h.get("status")) == "0",
                    "triggers": len(trig),
                    "en_problema": len(activos),
                })

            pr = zbx("problem.get", {
                "output": ["eventid", "name", "severity"],
                "recent": True, "sortfield": ["eventid"], "sortorder": "DESC",
            }, auth)["result"]
            for x in pr[:20]:
                sev = int(x.get("severity", 0))
                data["problemas"].append({
                    "nombre": x.get("name"),
                    "sev": sev,
                })
                data["alerts"].append({
                    "sev": {0: "INFO", 1: "INFO", 2: "AVISO", 3: "MEDIA",
                            4: "ALTA", 5: "CRITICA"}.get(sev, "INFO"),
                    "msg": x.get("name") or "problema sin nombre",
                })

            # Las interfaces salen de los items de pfSense. El nombre real
            # esta en el <name> del item (p. ej. "Interface [em2(WAN1ISPA)]
            # : Inbound..."), no en la clave, que solo trae el indice.
            items = zbx("item.get", {
                "output": ["key_", "lastvalue", "name"],
                "host": "PFSENSE",
                "search": {"key_": "net.if.in.block.v4.bps"},
            }, auth).get("result", [])
            vistos = set()
            for it in items:
                m = re.search(r"\[([^\]]+?)(?:\(([^)]*)\))?\]", it.get("name", ""))
                if not m:
                    continue
                dev = m.group(1)
                etiqueta = m.group(2) or dev
                if etiqueta in vistos:
                    continue
                vistos.add(etiqueta)
                # Un item de trafico con valor es que la interfaz pasa datos
                activa = it.get("lastvalue") not in (None, "", "0")
                reg = {"name": etiqueta, "dev": dev, "ip": "—", "up": activa}
                if etiqueta.upper().startswith("WAN"):
                    reg["latency"] = "—"
                    data["wans"].append(reg)
                else:
                    data["interfaces"].append(reg)
        except Exception as e:
            data["zbx_error"] = f"{type(e).__name__}: {e}"
            data["fuente"] = "ping (error de Zabbix)"
            auth = None

    if not auth:
        # Respaldo: ping, que solo funciona si el NOC corre dentro del
        # laboratorio. Se declara en "fuente" para no mentir.
        for name, ip in ISP_GATEWAYS:
            up = ping(ip)
            ms = latency(ip) if up else None
            data["wans"].append({"name": name, "ip": ip, "up": up,
                                 "latency": f"{ms:.1f} ms" if ms is not None else "—"})
        data["interfaces"] = [{"name": n, "dev": d, "ip": ip, "up": ping(ip)}
                              for n, d, ip in INTERFACES]
        for w in data["wans"]:
            if not w["up"]:
                data["alerts"].append({"sev": "CRITICA",
                                       "msg": f"Enlace {w['name']} caido ({w['ip']})"})

    services = [{"name": k, "host": h, "port": p, "up": port_open(h, p)}
                for k, (h, p) in PORTS.items()]
    data["services"] = services
    for s in services:
        if not s["up"]:
            data["alerts"].append({"sev": "MEDIA",
                                   "msg": f"Servicio {s['name']} no accesible"})

    state["history"].append({"ts": data["ts"], "alerts": len(data["alerts"])})
    state["history"] = state["history"][-60:]
    return data


PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>SierraNet NOC</title><meta http-equiv="refresh" content="15">
<style>
:root{{--bg:#0b1220;--card:#131c2e;--fg:#e6edf7;--muted:#8b9bb4;--ok:#2ecc71;--bad:#e74c3c;
--warn:#f39c12;--accent:#0ea5e9}}
*{{box-sizing:border-box}}
body{{margin:0;font:15px/1.5 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}}
header{{padding:18px 26px;background:linear-gradient(90deg,#0a1526,#13233d);
border-bottom:1px solid #1e2b42;display:flex;justify-content:space-between;align-items:center}}
h1{{margin:0;font-size:21px;letter-spacing:.4px}}
h1 span{{color:var(--accent)}}
.meta{{color:var(--muted);font-size:13px;text-align:right}}
main{{padding:22px 26px;display:grid;gap:20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:18px}}
.card{{background:var(--card);border:1px solid #1e2b42;border-radius:12px;padding:16px 18px}}
.card h2{{margin:0 0 12px;font-size:14px;text-transform:uppercase;letter-spacing:1px;color:var(--muted)}}
.row{{display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid #1a2438}}
.row:last-child{{border:0}}
.dot{{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:8px}}
.up{{background:var(--ok);box-shadow:0 0 8px var(--ok)}}
.down{{background:var(--bad);box-shadow:0 0 8px var(--bad)}}
.mono{{font-family:ui-monospace,Consolas,monospace;color:var(--muted);font-size:13px}}
.alert{{padding:10px 12px;border-radius:8px;margin-bottom:8px;font-size:14px}}
.sev-CRITICA{{background:#3a1414;border-left:4px solid var(--bad)}}
.sev-ALTA{{background:#3a2a10;border-left:4px solid var(--warn)}}
.sev-MEDIA{{background:#1a2a3a;border-left:4px solid var(--accent)}}
.none{{color:var(--ok);font-weight:600}}
.topo{{font-family:ui-monospace,Consolas,monospace;font-size:13px;line-height:1.75;
white-space:pre;color:#c7d6ea;overflow-x:auto}}
.big{{font-size:30px;font-weight:700}}
</style></head><body>
<header><h1>SierraNet <span>NOC</span></h1>
<div class="meta">{ts} · uptime {uptime}<br>fuente: <b>{fuente}</b> · auto-refresh 15 s</div></header>
<main>
<div class="grid">
  <div class="card"><h2>1 · Estado general — Enlaces WAN</h2>{wans}</div>
  <div class="card"><h2>1 · Estado general — Servicios</h2>{services}</div>
  <div class="card"><h2>1 · Estado general — Disponibilidad</h2>
    <div class="row"><span>WANs arriba</span><span class="big">{wan_up}/{wan_total}</span></div>
    <div class="row"><span>Interfaces arriba</span><span class="big">{if_up}/{if_total}</span></div>
    <div class="row"><span>Alertas vigentes</span><span class="big">{nalerts}</span></div>
  </div>
</div>
<div class="card"><h2>2 · Hosts monitoreados (Zabbix)</h2>{hosts}</div>
<div class="card"><h2>2 · Mapa de topología</h2>
<div class="topo">   ISP-A            ISP-B            ISP-C
 100.64.10.1/30   100.64.20.1/30   100.64.30.1/30
      |                |                |
      \\________________|________________/
                       |
            +-----------------------+
            |   pfSense CE 2.7.2    |
            |  NAT · FW · LB · DHCP |
            +-----------+-----------+
                        |
   +----------+---------+---------+----------+
   |          |                   |          |
 VLAN 10      VLAN 20          em7      VLAN 40
 RESIDENCIAL   NEGOCIOS       GESTION    SERVICIOS
 10 clientes 2 clientes         NOC       DNS/HTTP
</div></div>
<div class="grid">
  <div class="card"><h2>3 · Alertas vigentes</h2>{alerts}</div>
  <div class="card"><h2>3 · Métricas operativas — Interfaces</h2>{ifaces}</div>
</div>
</main></body></html>"""


def render(d):
    def row(name, ok, extra=""):
        cls = "up" if ok else "down"
        return (f'<div class="row"><span><span class="dot {cls}"></span>{name}</span>'
                f'<span class="mono">{extra}</span></div>')
    wans = "".join(row(f"{w['name']} · {w['ip']}", w["up"], w["latency"]) for w in d["wans"])
    services = "".join(row(f"{s['name']} · {s['host']}:{s['port']}", s["up"], "abierto" if s["up"] else "cerrado")
                       for s in d["services"])
    ifaces = "".join(row(f"{i['name']} ({i['dev']})", i["up"], i["ip"]) for i in d["interfaces"])
    hosts = "".join(
        row(f"{h['host']} · {h['ip']}",
            h["habilitado"] and h["en_problema"] == 0,
            f"{h['triggers']} triggers" + (f" · {h['en_problema']} en problema"
                                           if h["en_problema"] else ""))
        for h in d.get("hosts", []))
    if not hosts:
        hosts = ('<div class="row"><span class="none">'
                 'Sin datos de Zabbix: revisa el reenvío 28080 (nms_nic.py)</span></div>')
    if d["alerts"]:
        alerts = "".join(f'<div class="alert sev-{a["sev"]}"><b>{a["sev"]}</b> — {a["msg"]}</div>'
                         for a in d["alerts"])
    else:
        alerts = '<div class="row"><span class="none">✓ Sin alertas — todos los sistemas operativos</span></div>'
    up = lambda xs: sum(1 for x in xs if x["up"])
    return PAGE.format(
        ts=d["ts"],
        uptime=f"{d['uptime_s']//3600}h{(d['uptime_s']%3600)//60}m",
        wans=wans, services=services, ifaces=ifaces, alerts=alerts,
        hosts=hosts, fuente=d.get("fuente", "—"),
        wan_up=up(d["wans"]), wan_total=len(d["wans"]),
        if_up=up(d["interfaces"]), if_total=len(d["interfaces"]),
        nalerts=len(d["alerts"]),
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/status":
            body = json.dumps(collect(), indent=1).encode()
            ctype = "application/json"
        else:
            body = render(collect()).encode()
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("NOC_PORT", "8081"))
    print(f"SierraNet NOC en http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
