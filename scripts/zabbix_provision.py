"""Aprovisiona SierraNet en Zabbix 7.0 por API JSON-RPC.

Uso:
  python scripts\\zabbix_provision.py --url http://127.0.0.1:18080 --user Admin --password zabbix [--phase hosts|triggers|actions|dashboards|sla|all]

El appliance corre en SRV-NMS (10.10.30.10). Desde el host Windows se llega por
el NIC user-mode inyectado en QEMU (hostfwd 127.0.0.1:18080-:80).
"""
import argparse
import json
import sys
import urllib.request

API = "http://127.0.0.1:18080/api_jsonrpc.php"
AUTH = None


def call(method, params, auth=True, url=API):
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    if auth and AUTH:
        payload["auth"] = AUTH
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json-rpc"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.loads(r.read().decode())
    if "error" in body:
        raise RuntimeError(f"{method}: {body['error']}")
    return body["result"]


def login(url, user, password):
    global AUTH, API
    API = url
    AUTH = None
    AUTH = call("user.login", {"username": user, "password": password}, auth=False)
    return AUTH


def group_id(name):
    res = call("hostgroup.get", {"output": ["groupid"], "filter": {"name": name}})
    if res:
        return res[0]["groupid"]
    return call("hostgroup.create", {"name": name})["groupids"][0]


def template_ids(names):
    out = {}
    for n in names:
        res = call("template.get", {"output": ["templateid"], "filter": {"host": n}})
        if not res:
            raise RuntimeError(f"plantilla no encontrada: {n}")
        out[n] = res[0]["templateid"]
    return out


def host_exists(host):
    return call("host.get", {"output": ["hostid"], "filter": {"host": host}})


def make_host(host, group, templates, interfaces, description="", tags=None):
    if host_exists(host):
        print(f"  ya existe {host}")
        return host_exists(host)[0]["hostid"]
    payload = {
        "host": host,
        "groups": [{"groupid": g} for g in group],
        "templates": [{"templateid": t} for t in templates],
        "interfaces": interfaces,
        "description": description,
        "tags": tags or [],
        "inventory_mode": -1,
    }
    res = call("host.create", payload)
    print(f"  creado {host} -> {res['hostids'][0]}")
    return res["hostids"][0]


def snmp_iface(ip, port=161, details=2):
    return {"type": 2, "main": 1, "useip": 1, "ip": ip, "dns": "",
            "port": str(port), "details": {"version": 2, "community": "sierra2026",
                                           "bulk": 1}}


def agent_iface(ip, port=10050):
    return {"type": 1, "main": 1, "useip": 1, "ip": ip, "dns": "",
            "port": str(port), "details": {}}


def phase_hosts():
    g_core = group_id("SierraNet-Core")
    g_cli = group_id("SierraNet-Clientes")
    g_srv = group_id("SierraNet-Servidores")
    t = template_ids(["PFSense by SNMP", "Network Generic Device by SNMP",
                      "ICMP Ping", "Linux by Zabbix agent"])
    print("Hosts:")
    make_host("PFSENSE", [g_core], [t["PFSense by SNMP"], t["ICMP Ping"]],
             [agent_iface("10.10.30.1", 10050), snmp_iface("10.10.30.1")],
             "pfSense CE 2.7.2 - router de borde SierraNet (VLAN 30 = 10.10.30.1)")
    make_host("SRV-NMS", [g_srv], [t["Linux by Zabbix agent"]],
             [agent_iface("10.10.30.10")],
             "Zabbix Server 7.0.32 appliance - VLAN 30")
    make_host("SRV-SERVICIOS", [g_srv], [t["ICMP Ping"]],
             [agent_iface("10.10.40.10")],
             "Servidor de servicios (DNS/HTTP/SSH) - VLAN 40. Agente 2 pendiente: VM en kernel panic durante el despliegue")
    for name, ip in (("ISP-A", "100.64.10.1"), ("ISP-B", "100.64.20.1"),
                     ("ISP-C", "100.64.30.1")):
        make_host(name, [g_core], [t["ICMP Ping"]], [agent_iface(ip, 10050)],
                 f"Router proveedor {name} (100.64.{ip.split('.')[2]}.1/30)")
    # Muestra de clientes residenciales (interfaces directas em8..em17)
    for i in range(1, 4):
        make_host(f"C-R{i:02d}", [g_cli], [t["ICMP Ping"]],
                 [agent_iface(f"10.10.10.{100 + i}", 10050)],
                 f"Cliente residencial C-R{i:02d} en em{7 + i}")


def phase_triggers():
    """Triggers FCAPS propios (los de plantilla ya cubren ICMP y SNMP)."""
    hosts = {h["host"]: h["hostid"] for h in
             call("host.get", {"output": ["hostid", "host"]})}
    def add(name, expr, severity, descr, tags):
        if call("trigger.get", {"output": ["triggerid"], "filter": {"description": name}}):
            print(f"  ya existe trigger {name}")
            return
        call("trigger.create", {"description": name, "expression": expr,
                                "priority": severity, "comments": descr,
                                "tags": [{"tag": k, "value": v} for k, v in tags]})
        print(f"  trigger {name} (sev {severity})")
    # F: host sin agente
    add("FCAPS-F: SRV-NMS sin agente Zabbix", f"last(/SRV-NMS/agent.ping)=0", 3,
        "El agente del NMS no responde", [("fcap", "F"), ("service", "nms")])
    # F: WAN ISP-A con pérdida
    add("FCAPS-F: ISP-A WAN caida", "min(/ISP-A/icmpping,#3)=0", 5,
        "Tres sondeos ICMP consecutivos fallidos al router ISP-A",
        [("fcap", "F"), ("service", "wan"), ("isp", "A")])
    add("FCAPS-F: ISP-B WAN caida", "min(/ISP-B/icmpping,#3)=0", 5,
        "Tres sondeos ICMP consecutivos fallidos al router ISP-B",
        [("fcap", "F"), ("service", "wan"), ("isp", "B")])
    add("FCAPS-F: ISP-C WAN caida", "min(/ISP-C/icmpping,#3)=0", 4,
        "Tres sondeos ICMP consecutivos fallidos al router ISP-C",
        [("fcap", "F"), ("service", "wan"), ("isp", "C")])
    # P: latencia alta en pfSense
    add("FCAPS-P: latencia pfSense > 20 ms", "avg(/PFSENSE/icmppingsec,5m)>0.02", 2,
        "Latencia promedio al gateway de gestion por encima de 20 ms",
        [("fcap", "P"), ("service", "lan")])
    # F: interfaz de gestion caida (item del template de pfSense)
    add("FCAPS-F: interfaz WAN de pfSense down",
        "last(/PFSENSE/net.if.status[ifOperStatus.1])=2", 4,
        "Una interfaz WAN del router reporta ifOperStatus=down via SNMP",
        [("fcap", "F"), ("service", "wan")])


def phase_actions():
    """Media type Script -> log local en el appliance; accion por severidad."""
    mt = call("mediatype.get", {"output": ["mediatypeid"], "filter": {"name": "SierraNet-Log"}})
    if mt:
        mtid = mt[0]["mediatypeid"]
    else:
        mtid = call("mediatype.create", {
            "name": "SierraNet-Log",
            "type": 1,  # script
            "exec_path": "zbx-log.sh",
            "parameters": [
                {"sortorder": 1, "value": "{ALERT.SENDTO}"},
                {"sortorder": 2, "value": "{ALERT.SUBJECT}"},
                {"sortorder": 3, "value": "{ALERT.MESSAGE}"},
            ],
            "description": "Registra las alertas en /var/log/sierranet-zabbix-alerts.log (SMTP de laboratorio no disponible)",
        })["mediatypeids"][0]
        print(f"  media type SierraNet-Log -> {mtid}")
    # Usuario Admin con el medio
    users = call("user.get", {"output": ["userid"], "filter": {"username": "Admin"}})
    uid = users[0]["userid"]
    call("user.update", {"userid": uid,
                         "medias": [{"mediatypeid": mtid, "sendto": "noc@sierranet.mx",
                                     "active": 0, "severity": 63, "period": "1-7,00:00-24:00"}]})
    print("  medio asociado al usuario Admin")
    # Accion
    if call("action.get", {"output": ["actionid"], "filter": {"name": "SierraNet-NOC-Alertas"}}):
        print("  ya existe la accion")
        return
    call("action.create", {
        "name": "SierraNet-NOC-Alertas",
        "eventsource": 0,
        "status": 0,
        "esc_period": "1m",
        "filter": {"evaltype": 0,
                   "conditions": [{"conditiontype": 4, "operator": 5, "value": "2"}]},
        "operations": [{
            "operationtype": 0,
            "esc_step_from": 1, "esc_step_to": 2,
            "opmessage": {"default_msg": 1, "mediatypeid": mtid},
            "opmessage_usr": [{"userid": uid}],
        }],
        "recovery_operations": [{
            "operationtype": 0,
            "opmessage": {"default_msg": 1, "mediatypeid": mtid},
            "opmessage_usr": [{"userid": uid}],
        }],
    })
    print("  accion creada (dispara en severidad >= Warning)")


def phase_dashboards():
    """Tres dashboards del PDF: estado, topologia y alertas/metricas.

    Nota Zabbix 7: los valores de los campos de widget deben ser cadenas,
    y los widgets de tipo graph necesitan graphid o itemid validos.
    """
    existing = {d["name"] for d in call("dashboard.get", {"output": ["name"]})}

    def add(name, widgets):
        if name in existing:
            print(f"  ya existe dashboard {name}")
            return
        call("dashboard.create", {"name": name, "display_period": 30,
                                  "auto_start": 1, "pages": [{"widgets": widgets}]})
        print(f"  dashboard {name}")

    def w(typ, name, x, y, width, height, fields=None):
        return {"type": typ, "name": name, "x": x, "y": y,
                "width": width, "height": height, "fields": fields or []}

    # ---- Vista 1: estado general ----
    add("SierraNet - Vista 1 Estado general", [
        w("problems", "Problemas actuales", 0, 0, 12, 5,
          [{"type": 0, "name": "show", "value": "3"},
           {"type": 1, "name": "severity", "value": "5"}]),
        w("problemsbysv", "Problemas por severidad", 12, 0, 6, 5),
        w("hostavail", "Disponibilidad de hosts", 0, 5, 12, 5),
        w("clock", "Fecha y hora", 18, 0, 6, 3),
    ])

    # ---- Vista 2: topologia y latencia ----
    add("SierraNet - Vista 2 Topologia", [
        w("svggraph", "Latencia WAN (icmppingsec)", 0, 0, 24, 8),
        w("problems", "Estado de enlaces", 0, 8, 24, 6,
          [{"type": 0, "name": "show", "value": "3"}]),
    ])

    # ---- Vista 3: alertas y metricas ----
    add("SierraNet - Vista 3 Alertas y metricas", [
        w("problemsbysv", "Alertas por severidad", 0, 0, 8, 4),
        w("problems", "Ultimas alertas", 8, 0, 16, 8,
          [{"type": 0, "name": "show", "value": "1"}]),
        w("svggraph", "Latencia de los 3 enlaces WAN", 0, 8, 24, 8),
    ])


def phase_sla():
    """Servicios + SLA 99 % mensual (Zabbix 7 Services/SLA)."""
    if call("service.get", {"output": ["serviceid"], "filter": {"name": "WAN residencial"}}):
        print("  ya existe servicio WAN residencial")
        return
    svc = call("service.create", {
        "name": "WAN residencial",
        "algorithm": 2,
        "sortorder": 0,
        "problem_tags": [{"tag": "service", "value": "wan", "operator": 0}],
        "status_rules": [],
        "parents": [],
        "children": [],
    })["serviceids"][0]
    print(f"  servicio WAN residencial -> {svc}")
    call("sla.create", {
        "name": "SLA WAN 99% mensual",
        "period": 1,
        "slo": 99,
        "effective_date": 0,
        "service_tags": [{"tag": "service", "value": "wan", "operator": 0}],
        "description": "Disponibilidad mensual de los enlaces WAN (FCAPS P/A)",
        "timezone": "UTC",
        "excluded_downtimes": [],
    })
    print("  SLA creado (99% mensual)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:18080/api_jsonrpc.php")
    ap.add_argument("--user", default="Admin")
    ap.add_argument("--password", default="zabbix")
    ap.add_argument("--phase", default="all",
                    choices=["hosts", "triggers", "actions", "dashboards", "sla", "all"])
    a = ap.parse_args()
    login(a.url, a.user, a.password)
    print("autenticado; version", call("apiinfo.version", {}, auth=False))
    phases = {"hosts": phase_hosts, "triggers": phase_triggers,
              "actions": phase_actions, "dashboards": phase_dashboards,
              "sla": phase_sla}
    for name, fn in phases.items():
        if a.phase in ("all", name):
            print(f"-- fase {name}")
            fn()
    return 0


if __name__ == "__main__":
    sys.exit(main())
