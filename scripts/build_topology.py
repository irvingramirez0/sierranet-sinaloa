"""Construye y verifica la topología SierraNet-ISP en GNS3 vía API REST.

Uso:
  python scripts\\build_topology.py --recreate   # borra y reconstruye el proyecto
  python scripts\\build_topology.py --verify     # solo verifica el proyecto existente

Reglas de servidor verificadas empíricamente (GNS3 2.2.61 + QEMU 11.1):
  * POST /templates exige compute_id="local" o devuelve 400 (schema error).
  * Las plantillas y nodos QEMU necesitan qemu_path y options="-accel whpx".
  * Los nodos creados desde plantillas integradas (compute_id null) exigen
    compute_id="local" en el POST o devuelven 404 "Compute ID None doesn't exist".
  * El nodo NAT integrado exige VMware (vmnet8) y no existe en este host;
    por eso NAT-OUT cae al nodo cloud atado a la interfaz de salida del host
    (ruling 5 del brief, también el diseño de guia-topologia-gns3.md).
"""
import argparse
import json
import subprocess
import sys
import time
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.gns3_env import api, start_server  # noqa: E402
from scripts.templates import (  # noqa: E402
    LINKS, NAT_CLOUD_TEMPLATE, NAT_OUT_IFACE_FALLBACK, NODE_POS, NODES,
    QEMU_BIN, QEMU_OPTIONS, TEMPLATES,
)

PROJECT = "SierraNet-ISP"
NAT_NODE = "NAT-OUT"


class BuildError(RuntimeError):
    """Error de construcción: el proyecto debe descartarse."""


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def template_index():
    """id por (nombre, tipo) de todas las plantillas del servidor."""
    return {(t["name"], t["template_type"]): t for t in api("GET", "/templates")}


def find_project():
    for p in api("GET", "/projects"):
        if p["name"] == PROJECT:
            return p
    return None


def host_egress_interface():
    """Alias de la interfaz con gateway por defecto (la que da salida a Internet)."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-NetIPConfiguration | Where-Object {$_.IPv4DefaultGateway} | "
             "Select-Object -First 1).InterfaceAlias"],
            capture_output=True, text=True, timeout=30)
        name = out.stdout.strip()
        if name:
            return name
    except Exception:
        pass
    return NAT_OUT_IFACE_FALLBACK


def http_detail(err):
    """Cuerpo JSON del HTTPError para diagnósticos legibles."""
    try:
        return json.loads(err.read().decode()).get("message", "")
    except Exception:
        return ""


# --------------------------------------------------------------------------- #
# Plantillas
# --------------------------------------------------------------------------- #
def delete_owned_templates():
    """Borra las plantillas no integradas que este script gestiona."""
    owned = {t["name"] for t in TEMPLATES.values() if t["template_type"] == "qemu"}
    owned.add(NAT_CLOUD_TEMPLATE["name"])
    for t in api("GET", "/templates"):
        if not t.get("builtin") and t["name"] in owned:
            api("DELETE", "/templates/" + t["template_id"])
            print(f"  plantilla eliminada: {t['name']}")


def template_drift(existing, spec):
    """Campos del template existente que no coinciden con la definición."""
    wanted = {k: spec[k] for k in ("adapters", "ram", "hda_disk_image", "cdrom_image")
              if spec.get(k) is not None}
    wanted["options"] = QEMU_OPTIONS
    wanted["qemu_path"] = QEMU_BIN
    return {k: v for k, v in wanted.items() if existing.get(k) != v}


def ensure_templates(recreate):
    if recreate:
        delete_owned_templates()

    index = template_index()
    mapping = {}

    for key, spec in TEMPLATES.items():
        kind = spec["template_type"]
        if kind == "nat":
            # El nodo NAT integrado se usa si el host lo soporta; si no, se
            # sustituye por un nodo cloud (ver create_nodes).
            builtin = next((t for t in index.values()
                            if t["template_type"] == "nat" and t.get("builtin")), None)
            if builtin is None:
                raise BuildError("el servidor no ofrece la plantilla integrada NAT")
            mapping[key] = builtin["template_id"]
            continue
        if kind == "vpcs":
            builtin = next((t for t in index.values()
                            if t["template_type"] == "vpcs" and t.get("builtin")), None)
            if builtin is None:
                raise BuildError("el servidor no ofrece la plantilla integrada VPCS")
            mapping[key] = builtin["template_id"]
            continue

        existing = index.get((spec["name"], kind))
        if existing is not None:
            drift = template_drift(existing, spec)
            if drift:
                api("PUT", "/templates/" + existing["template_id"], **drift)
                print(f"  plantilla corregida: {spec['name']} ({', '.join(sorted(drift))})")
            else:
                print(f"  plantilla reutilizada: {spec['name']}")
            mapping[key] = existing["template_id"]
            continue

        payload = {k: v for k, v in spec.items() if v is not None}
        payload["compute_id"] = "local"
        if kind == "qemu":
            payload["qemu_path"] = QEMU_BIN
            payload["options"] = QEMU_OPTIONS
            payload["linked_clone"] = True
        t = api("POST", "/templates", **payload)
        mapping[key] = t["template_id"]
        print(f"  plantilla creada: {spec['name']} ({kind})")

    return mapping


class NatCloudTemplate:
    """Plantilla cloud de respaldo para NAT-OUT (3 puertos -> NIC del host)."""

    NAME = NAT_CLOUD_TEMPLATE["name"]

    @staticmethod
    def ensure():
        for t in api("GET", "/templates"):
            if t["name"] == NatCloudTemplate.NAME and not t.get("builtin"):
                return t["template_id"]
        iface = host_egress_interface()
        # template_type cloud no admite console_type en su esquema.
        t = api(
            "POST", "/templates",
            name=NatCloudTemplate.NAME, template_type="cloud", compute_id="local",
            symbol=NAT_CLOUD_TEMPLATE["symbol"],
            ports_mapping=[{"interface": iface, "name": f"WAN-{c}", "port_number": i,
                            "type": "ethernet"} for i, c in enumerate("ABC")])
        print(f"  plantilla creada: {NatCloudTemplate.NAME} (cloud, iface={iface})")
        return t["template_id"]


# --------------------------------------------------------------------------- #
# Nodos
# --------------------------------------------------------------------------- #
def nat_supported(nat_template_id):
    """Prueba el nodo NAT integrado en un proyecto desechable.

    Se hace en un proyecto aparte porque un POST de NAT fallido deja el nombre
    reservado en el proyecto: GNS3 renombraría luego el nodo cloud a NAT-OUT1.
    """
    probe = "SierraNet-NAT-PROBE"
    for p in api("GET", "/projects"):
        if p["name"] == probe:
            api("DELETE", "/projects/" + p["project_id"])
            time.sleep(2)
    pid = api("POST", "/projects", name=probe)["project_id"]
    try:
        api("POST", f"/projects/{pid}/templates/{nat_template_id}",
            name="NAT-OUT", x=0, y=0, compute_id="local")
        return True, ""
    except urllib.error.HTTPError as err:
        return False, http_detail(err)
    finally:
        try:
            api("DELETE", f"/projects/{pid}")
        except Exception as cleanup_err:  # noqa: BLE001
            print(f"  aviso: no se pudo borrar el proyecto de prueba NAT: {cleanup_err}",
                  file=sys.stderr)


def create_nodes(pid, tpl_ids, nat_template_id):
    created = {}
    cloud_tpl = None
    nat_ok, nat_reason = nat_supported(nat_template_id)
    if nat_ok:
        print("  nodo NAT integrado disponible")
    else:
        print(f"  nodo NAT no soportado por el host ({nat_reason}); "
              f"NAT-OUT se crea como nodo cloud atado a la NIC de salida")

    for name, key in NODES:
        x, y = NODE_POS.get(name, (0, 0))
        if key == "nat" and not nat_ok:
            if cloud_tpl is None:
                cloud_tpl = NatCloudTemplate.ensure()
            node = api("POST", f"/projects/{pid}/templates/{cloud_tpl}",
                       name=name, x=x, y=y, compute_id="local")
            created[name] = dict(node, _template="cloud")
            continue
        if key == "nat":
            node = api("POST", f"/projects/{pid}/templates/{nat_template_id}",
                       name=name, x=x, y=y, compute_id="local")
            created[name] = dict(node, _template="nat")
            continue

        node = api("POST", f"/projects/{pid}/templates/{tpl_ids[key]}",
                   name=name, x=x, y=y, compute_id="local")
        created[name] = dict(node, _template=key)
    return created


def configure_qemu_nodes(pid, nodes):
    """Fija options/qemu_path en cada nodo QEMU (defensa en profundidad)."""
    for name, node in nodes.items():
        if node["node_type"] != "qemu":
            continue
        props = dict(api("GET", f"/projects/{pid}/nodes/{node['node_id']}")["properties"])
        props["options"] = QEMU_OPTIONS
        props["qemu_path"] = QEMU_BIN
        api("PUT", f"/projects/{pid}/nodes/{node['node_id']}", properties=props)


def configure_nat_out(pid, nodes):
    """Ata el nodo cloud NAT-OUT a la NIC del host y nombra sus 3 puertos WAN."""
    node = nodes[NAT_NODE]
    if node["node_type"] != "cloud":
        return
    full = api("GET", f"/projects/{pid}/nodes/{node['node_id']}")
    interfaces = full["properties"].get("interfaces", [])
    iface = host_egress_interface()
    names = [i["name"] for i in interfaces]
    if iface not in names:
        non_special = [i["name"] for i in interfaces if not i.get("special")]
        iface = non_special[0] if non_special else (names[0] if names else iface)
    props = dict(full["properties"])
    props["ports_mapping"] = [
        {"interface": iface, "name": f"WAN-{c}", "port_number": i, "type": "ethernet"}
        for i, c in enumerate("ABC")]
    api("PUT", f"/projects/{pid}/nodes/{node['node_id']}", properties=props)
    print(f"  NAT-OUT atado a la interfaz del host: {iface}")


# --------------------------------------------------------------------------- #
# Enlaces
# --------------------------------------------------------------------------- #
def create_links(pid, nodes):
    cloud_ports_used = 0
    for a_name, a_adapter, b_name, b_adapter in LINKS:
        ends = []
        for name, adapter in ((a_name, a_adapter), (b_name, b_adapter)):
            node = nodes[name]
            port = 0
            if name == NAT_NODE and node["node_type"] == "cloud":
                # Un puerto cloud sólo admite un enlace: se asigna el siguiente
                # puerto WAN-A/B/C en orden de aparición de LINKS.
                port = cloud_ports_used
                cloud_ports_used += 1
            ends.append({"node_id": node["node_id"],
                         "adapter_number": adapter,
                         "port_number": port})
        try:
            api("POST", f"/projects/{pid}/links",
                nodes=ends, suspend=False)
        except urllib.error.HTTPError as err:
            detail = http_detail(err)
            raise BuildError(
                f"enlace {a_name}[{a_adapter}] <-> {b_name}[{b_adapter}] "
                f"falló: HTTP {err.code} {detail}") from err
        shown = [f"{a_name}[{a_adapter}]",
                 f"{b_name}[{'p' + str(ends[1]['port_number']) if b_name == NAT_NODE and nodes[b_name]['node_type'] == 'cloud' else b_adapter}]"]
        print(f"  enlace {shown[0]} <-> {shown[1]}")


# --------------------------------------------------------------------------- #
# Tabla / verificación
# --------------------------------------------------------------------------- #
def print_table(nodes):
    rows = [(n["name"], n["node_id"], n.get("_template", n["node_type"]), n["status"])
            for n in sorted(nodes.values(), key=lambda n: n["name"])]
    widths = [max(len(str(r[i])) for r in rows + [("nombre", "node_id", "plantilla", "estado")])
              for i in range(4)]
    header = ("nombre", "node_id", "plantilla", "estado")
    line = "  ".join(h.ljust(w) for h, w in zip(header, widths))
    print("\n" + line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))


def expected_template(name):
    for n, key in NODES:
        if n == name:
            return key
    return None


def verify(pid):
    nodes = api("GET", f"/projects/{pid}/nodes")
    links = api("GET", f"/projects/{pid}/links")
    errors = []

    names = {n["name"] for n in nodes}
    expected = {n for n, _ in NODES}
    if names != expected:
        errors.append(f"nombres: faltan {sorted(expected - names)} "
                      f"sobran {sorted(names - expected)}")
    if len(nodes) != len(NODES):
        errors.append(f"nodos: {len(nodes)} != {len(NODES)}")
    if len(links) != len(LINKS):
        errors.append(f"enlaces: {len(links)} != {len(LINKS)}")

    by_id = {n["node_id"]: n for n in nodes}
    pairs = set()
    for link in links:
        a, b = link["nodes"]
        pairs.add(frozenset((by_id[a["node_id"]]["name"], by_id[b["node_id"]]["name"])))
    for a, _, b, _ in LINKS:
        if frozenset((a, b)) not in pairs:
            errors.append(f"falta enlace {a} <-> {b}")

    # Adaptadores del switch: exactamente 16 (ruling). El índice 0-based de los
    # enlaces debe coincidir además con el mapa de puertos.
    switch = next((n for n in nodes if n["name"] == "SW-CORE"), None)
    if switch:
        switch_ports = len(switch["ports"])
        if switch_ports != 16:
            errors.append(f"SW-CORE tiene {switch_ports} puertos (deben ser 16)")
        expected_ports = {x[3] if x[2] == "SW-CORE" else x[1]
                          for x in LINKS if "SW-CORE" in (x[0], x[2])}
        wired = set()
        for link in links:
            a, b = link["nodes"]
            for side in (a, b):
                if by_id[side["node_id"]]["name"] == "SW-CORE":
                    wired.add(side["adapter_number"])
        if wired != expected_ports:
            errors.append(f"puertos SW-CORE cableados {sorted(wired)} "
                          f"!= esperados {sorted(expected_ports)}")

    # Adaptadores por nodo según su plantilla (p. ej. PFSENSE 6, ISP-* 2,
    # SRV-* 1, C-N* 1, VPCS 1).
    for n in nodes:
        if n["node_type"] in ("cloud", "nat"):
            continue
        key = expected_template(n["name"])
        expected_adapters = TEMPLATES.get(key, {}).get("adapters", 1)
        if len(n["ports"]) != expected_adapters:
            errors.append(f"{n['name']} tiene {len(n['ports'])} adaptadores "
                          f"(se esperaban {expected_adapters})")

    for n in nodes:
        # Los nodos cloud (y NAT) son "started" por diseño: no son procesos
        # QEMU ni requieren arranque. Solo se exige stopped al resto.
        if n["node_type"] in ("cloud", "nat"):
            continue
        if n["status"] != "stopped":
            errors.append(f"{n['name']} está '{n['status']}', debe estar stopped")
        if n["node_type"] == "qemu":
            props = n.get("properties") or {}
            if "-accel whpx" not in (props.get("options") or ""):
                errors.append(f"{n['name']} sin options=-accel whpx")
            if props.get("qemu_path") != QEMU_BIN:
                errors.append(f"{n['name']} qemu_path incorrecto: {props.get('qemu_path')}")

    decorated = {n["name"]: dict(
        n, _template="cloud" if (n["name"] == NAT_NODE and n["node_type"] == "cloud")
        else expected_template(n["name"]) or n["node_type"]) for n in nodes}
    print_table(decorated)

    print(f"\nnodos: {len(nodes)} (esperados {len(NODES)}) · "
          f"enlaces: {len(links)} (esperados {len(LINKS)})")
    if errors:
        print("\nVERIFICACIÓN FALLIDA:")
        for e in errors:
            print("  -", e)
        return False
    print("VERIFICACIÓN OK")
    return True


# --------------------------------------------------------------------------- #
# Orquestación
# --------------------------------------------------------------------------- #
def recreate_project():
    current = find_project()
    if current:
        api("DELETE", "/projects/" + current["project_id"])
        print(f"proyecto {PROJECT} eliminado; esperando 5 s")
        time.sleep(5)
        for _ in range(20):
            if find_project() is None:
                break
            time.sleep(1)
    project = api("POST", "/projects", name=PROJECT)
    print(f"proyecto {PROJECT} creado ({project['project_id']})")
    if project.get("status") != "opened":
        try:
            api("POST", f"/projects/{project['project_id']}/open")
        except urllib.error.HTTPError as err:
            if err.code not in (400, 409):
                raise
    return project["project_id"]


def build(recreate):
    start_server()
    pid = recreate_project() if recreate else None
    if pid is None:
        current = find_project()
        if current is None:
            raise BuildError(f"no existe el proyecto {PROJECT}; use --recreate")
        if api("GET", f"/projects/{current['project_id']}/nodes"):
            raise BuildError(
                f"el proyecto {PROJECT} ya tiene nodos; use --recreate o --verify")
        pid = current["project_id"]

    try:
        print("plantillas:")
        tpl_ids = ensure_templates(recreate)
        nat_template_id = tpl_ids["nat"]

        print("nodos:")
        nodes = create_nodes(pid, tpl_ids, nat_template_id)
        configure_qemu_nodes(pid, nodes)
        configure_nat_out(pid, nodes)

        print("enlaces:")
        create_links(pid, nodes)

        fresh = {n["name"]: n for n in api("GET", f"/projects/{pid}/nodes")}
        for name, node in nodes.items():
            if name in fresh:
                fresh[name]["_template"] = node["_template"]
            else:
                print(f"ADVERTENCIA: {name} se llama {sorted(fresh)} tras crearse",
                      file=sys.stderr)
        print("\nTOPOLOGÍA CONSTRUIDA")
        if not verify(pid):
            raise BuildError("la topología no coincide con la definición")
    except (BuildError, urllib.error.HTTPError) as err:
        detail = http_detail(err) if isinstance(err, urllib.error.HTTPError) else ""
        print(f"\nERROR: {err} {detail}".rstrip(), file=sys.stderr)
        print(f"descartando proyecto {PROJECT} para no dejarlo a medias", file=sys.stderr)
        try:
            api("DELETE", f"/projects/{pid}")
        except Exception as cleanup_err:  # noqa: BLE001
            print(f"no se pudo borrar el proyecto: {cleanup_err}", file=sys.stderr)
        raise

    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--recreate", action="store_true",
                       help="borra el proyecto y lo reconstruye")
    group.add_argument("--verify", action="store_true",
                       help="solo verifica el proyecto existente")
    args = ap.parse_args()

    try:
        if args.verify:
            project = find_project()
            if project is None:
                print(f"ERROR: no existe el proyecto {PROJECT}", file=sys.stderr)
                return 1
            return 0 if verify(project["project_id"]) else 1
        return build(args.recreate)
    except BuildError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    except urllib.error.HTTPError as err:
        print(f"ERROR HTTP {err.code}: {http_detail(err)}", file=sys.stderr)
        return 2
    except RuntimeError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    except urllib.error.URLError as err:
        print(f"ERROR de conexión con gns3server: {err.reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
