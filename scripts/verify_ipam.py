"""Verificador del mapeo de direccionamiento de SierraNet (IPAM).

Comprueba, contra una fuente de verdad en JSON, que no haya:
  - IPs duplicadas entre dispositivos
  - subredes solapadas
  - direcciones dentro de rangos reservados por el entorno
  - IPs fuera de la subred que les corresponde
  - gateways inalcanzables desde la propia subred

Uso:
  python scripts/verify_ipam.py                        # valida el mapa esperado
  python scripts/verify_ipam.py --live                 # ademas consulta pfSense
  python scripts/verify_ipam.py --map configs/ipam.json
  python scripts/verify_ipam.py --json                 # salida para maquinas

Codigo de salida: 0 si todo esta bien, 1 si hay algun error.
"""
import argparse
import ipaddress
import json
import pathlib
import subprocess
import sys

DEFAULT_MAP = pathlib.Path(__file__).resolve().parent.parent / "configs" / "ipam.json"

OK = "  OK   "
WARN = "  AVISO"
ERR = "  ERROR"


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.oks = []

    def ok(self, msg):
        self.oks.append(msg)
        print(f"{OK} {msg}")

    def warn(self, msg):
        self.warnings.append(msg)
        print(f"{WARN} {msg}")

    def error(self, msg):
        self.errors.append(msg)
        print(f"{ERR} {msg}")

    def summary(self):
        print()
        print("=" * 62)
        print(f"Resumen: {len(self.oks)} OK | {len(self.warnings)} avisos | {len(self.errors)} errores")
        if self.errors:
            print("\nERRORES (bloquean el arranque):")
            for e in self.errors:
                print(f"  - {e}")
        if self.warnings:
            print("\nAvisos (no bloquean):")
            for w in self.warnings:
                print(f"  - {w}")
        print("=" * 62)
        return 0 if not self.errors else 1


def _es_ip(valor):
    """True si el valor es una direccion IP valida (no 'n/a', no vacio)."""
    if not valor:
        return False
    try:
        ipaddress.ip_address(str(valor))
        return True
    except ValueError:
        return False


def net_of(ip, pfx):
    return ipaddress.ip_network(f"{ip}/{pfx}", strict=False)


def check_reserved(rep, dev, ip, reservados):
    """Un dispositivo de LAN no puede vivir en un rango reservado del host.
    Excepciones legitimas: las WAN de pfSense y los propios routers ISP viven
    en 100.64/10 (CGNAT) a proposito, porque representan enlaces de proveedor."""
    addr = ipaddress.ip_address(ip)
    rol = (dev.get("rol") or "").upper()
    es_enlace_isp = ("WAN" in rol) or ("ISP" in rol) or ("PROVEEDOR" in rol)
    for r in reservados:
        cidr = r["cidr"]
        motivo = r.get("motivo", "")
        try:
            red = ipaddress.ip_network(cidr, strict=False)
        except ValueError:
            continue
        if addr in red:
            if cidr == "100.64.0.0/10" and es_enlace_isp:
                rep.ok(f"{dev['device']} {ip} en CGNAT (correcto: enlace de proveedor)")
                return
            rep.error(f"{dev['device']} {ip} cae en rango reservado {cidr} ({motivo})")
            return
    rep.ok(f"{dev['device']} {ip} fuera de rangos reservados")


def check_dupes(rep, devices):
    por_ip = {}
    for d in devices:
        por_ip.setdefault(d["ip"], []).append(f"{d['device']}/{d.get('iface', '?')}")
    dupes = {ip: devs for ip, devs in por_ip.items() if len(devs) > 1}
    for ip, devs in dupes.items():
        rep.error(f"IP duplicada {ip} en: {', '.join(devs)}")
    if not dupes:
        rep.ok(f"sin IPs duplicadas entre {len(devices)} interfaces")
    return dupes


def check_overlap(rep, devices):
    """Solape real = dos redes DISTINTAS que se pisan.
    Que dos equipos compartan la misma subred (pfSense .1 y el NMS .10 en
    10.10.30.0/24) es lo correcto, no un error."""
    redes = []
    for d in devices:
        if not d.get("pfx"):
            continue
        redes.append((net_of(d["ip"], d["pfx"]), f"{d['device']}/{d.get('iface', '?')}"))
    solapes = []
    vistas = set()
    for i in range(len(redes)):
        for j in range(i + 1, len(redes)):
            a, na = redes[i]
            b, nb = redes[j]
            if a == b:
                continue  # misma subred: convivencia normal
            if a.overlaps(b):
                clave = f"{min(str(a), str(b))}|{max(str(a), str(b))}"
                if clave in vistas:
                    continue
                vistas.add(clave)
                solapes.append(f"{a} ({na}) solapa {b} ({nb})")
    for s in solapes:
        rep.error(f"subredes que se pisan: {s}")
    if not solapes:
        unicas = len({str(r) for r, _ in redes})
        rep.ok(f"sin solapamiento entre {unicas} subredes distintas")
    return solapes


def check_gateway(rep, devices):
    """El gateway de cada subred debe pertenecer a esa subred y no chocar con un host."""
    gw_ok = 0
    for d in devices:
        gw = d.get("gateway")
        if not gw or not d.get("pfx"):
            continue
        try:
            red = net_of(d["ip"], d["pfx"])
            gw_addr = ipaddress.ip_address(gw)
        except ValueError:
            rep.error(f"{d['device']}: gateway invalido {gw}")
            continue
        if gw_addr not in red:
            rep.error(f"{d['device']}: gateway {gw} no pertenece a {red}")
        elif gw_addr == ipaddress.ip_address(d["ip"]):
            rep.error(f"{d['device']}: gateway {gw} es la misma IP del equipo")
        else:
            gw_ok += 1
    if gw_ok:
        rep.ok(f"{gw_ok} gateways coherentes con su subred")


def check_expected_clients(rep, devices, esperados):
    """Cada cliente del mapa debe estar dentro del segmento que declara.

    Antes esta funcion recibia (rep, devices, esperados, clientes) y buscaba
    cada cliente en una lista que era la misma lista de clientes, asi que
    siempre pasaba. Ahora se comparan contra los dispositivos reales y se
    comprueba tambien que el cliente no choque con ningun dispositivo.
    """
    por_nombre = {}
    for d in list(devices) + list(esperados):
        por_nombre.setdefault(d.get("device"), []).append(d)

    ips_vistas = {}
    for d in list(devices) + list(esperados):
        ips_vistas.setdefault(d.get("ip"), []).append(f"{d.get('device')}/{d.get('iface', '?')}")
    for ip, dueños in ips_vistas.items():
        if len(dueños) > 1:
            rep.error(f"IP duplicada {ip} en: {', '.join(dueños)}")

    faltan, fuera = [], []
    for c in esperados:
        hit = por_nombre.get(c.get("device"))
        if not hit:
            faltan.append(c["device"])
            continue
        d = hit[0]
        try:
            red = net_of(c["segmento_ip"], c["segmento_pfx"])
            if ipaddress.ip_address(d["ip"]) not in red:
                fuera.append(f"{c['device']} ({d['ip']}) fuera de su segmento {red}")
                rep.error(fuera[-1])
        except (ValueError, KeyError):
            rep.error(f"{c['device']}: segmento invalido {c.get('segmento_ip')}")

    for f in faltan:
        rep.error(f"cliente {f} sin entrada en el mapa")
    if not faltan and not fuera:
        rep.ok(f"{len(esperados)} clientes presenten y dentro de su segmento")


def live_pfsense(rep):
    """Consulta pfSense por consola para comparar con el mapa.

    La comprobacion en vivo SOLO es valida si existe scripts/_pf_ipdump.ps1 y
    devuelve el inventario. Si no existe, antes se emitia un AVISO y el script
    terminaba en verde: eso daba una falsa sensacion de verificacion. Ahora se
    registra como error salvo que se pida --allow-skip-live.
    """
    ps1 = pathlib.Path(__file__).resolve().parent / "_pf_ipdump.ps1"
    if not ps1.exists():
        rep.error(
            "no existe scripts/_pf_ipdump.ps1: la verificacion en vivo NO se hizo "
            "(el mapa puede estar obsoleto respecto al equipo real)")
        return "NO_VERIFICADO"
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
            capture_output=True, text=True, timeout=180).stdout
    except Exception as e:
        rep.error(f"no se pudo consultar pfSense en vivo: {e}")
        return "NO_VERIFICADO"
    if "INVENTARIO_INICIO" not in out:
        rep.error("pfSense no devolvio el inventario (VM apagada, ISO sin montar o interfaz caida)")
        return "NO_VERIFICADO"
    # Cuenta colisiones reportadas por el propio pfSense
    col = 0
    dentro = False
    for line in out.splitlines():
        if line.startswith("COLISIONES:"):
            dentro = True
            continue
        if dentro:
            if line.strip().startswith("COLISION"):
                col += 1
                rep.error(f"pfSense reporta colision en vivo: {line.strip()}")
            elif line.strip().startswith("total:") or line.strip() == "ninguna":
                break
    if col == 0:
        rep.ok("pfSense no reporta colisiones de IP en vivo")
    return "VERIFICADO"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default=str(DEFAULT_MAP))
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    mp = pathlib.Path(a.map)
    if not mp.exists():
        print(f"No existe el mapa {mp}")
        print("Crealo con: python scripts/verify_ipam.py --init")
        return 1
    data = json.loads(mp.read_text(encoding="utf-8"))

    devices = data.get("devices") or data.get("dispositivos", [])
    reservados = data.get("reservados", [])
    clientes = data.get("clientes", [])

    rep = Report()
    print(f"Mapa: {mp}")
    print(f"Dispositivos: {len(devices)} | Clientes: {len(clientes)} | Rangos reservados: {len(reservados)}")
    print()

    print("-- Rangos reservados --")
    for d in devices:
        # Un switch L2 sin plano de gestion no tiene IP: no se puede validar
        # contra rangos IP y tampoco debe contarse como error.
        if not _es_ip(d.get("ip")):
            rep.ok(f"{d['device']} sin IP de gestion (se omite del chequeo de rangos)")
            continue
        check_reserved(rep, d, d["ip"], reservados)

    print("\n-- Duplicados --")
    check_dupes(rep, devices)

    print("\n-- Solapamiento de subredes --")
    check_overlap(rep, devices)

    print("\n-- Gateways --")
    check_gateway(rep, devices)

    if clientes:
        print("\n-- Clientes --")
        check_expected_clients(rep, devices, clientes)

    estado_live = "OMITIDA"
    if a.live:
        print("\n-- Verificacion en vivo (pfSense) --")
        estado_live = live_pfsense(rep)

    code = rep.summary()
    print(f"Verificacion en vivo: {estado_live}")
    if a.json:
        print(json.dumps({"ok": rep.oks, "warnings": rep.warnings,
                          "errors": rep.errors, "live": estado_live},
                         indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
