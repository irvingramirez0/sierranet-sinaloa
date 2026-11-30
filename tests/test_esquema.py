import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import esquema_a_json as E  # noqa: E402

FIXTURE = RAIZ / "tests" / "fixtures" / "esquema_minimo.md"


def test_limpiar_celda_quita_negritas_y_backticks():
    assert E.limpiar_celda("**10**") == "10"
    assert E.limpiar_celda("`LL_HOGAR`") == "LL_HOGAR"
    assert E.limpiar_celda("  vlan10  ") == "vlan10"


def test_tablas_encuentra_por_numero_de_seccion():
    t = E.tablas(FIXTURE.read_text(encoding="utf-8"))
    assert "2" in t and "5" in t
    assert len(t["2"]) == 1
    assert t["2"][0]["Zona"] == "Residencial"


def test_cliente_con_negritas_se_parsea_limpio():
    t = E.tablas(FIXTURE.read_text(encoding="utf-8"))
    assert t["5"][0]["Plan"] == "Hogar"
    assert t["5"][0]["Limiter"] == "LL_HOGAR"


def test_parsear_produce_las_claves_del_esquema():
    d = E.parsear(FIXTURE.read_text(encoding="utf-8"))
    for k in ("subredes", "clientes", "nodos", "switch", "limiters", "reglas"):
        assert k in d, f"falta la clave {k}"


def test_parsear_convierte_tipos():
    d = E.parsear(FIXTURE.read_text(encoding="utf-8"))
    s = d["subredes"][0]
    assert s["vlan"] == 10
    assert s["prefijo"] == 24
    c = d["clientes"][0]
    assert c["vlan"] == 10
    assert c["ip"] == "10.10.10.101"


def test_md5_texto_calcula_el_digest_correcto():
    # Valor calculado con hashlib.md5(b"hola").hexdigest()
    assert E.md5_texto("hola") == "4d186321c1a7f0f354b297e8914ab240"
    assert len(E.md5_texto("cualquier cosa")) == 32


def test_main_escribe_lf_sin_cr_y_con_salto_final(tmp_path, monkeypatch):
    """El JSON generado debe llevar LF, ningun CR y un salto de linea final.

    Protege el cambio a write_bytes: con write_text en Windows el archivo
    saldria en CRLF y la comparacion exacta de --check fallaria.
    """
    md = tmp_path / "ESQUEMA.md"
    md.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "esquema.json"
    monkeypatch.setattr(sys, "argv", [
        "esquema_a_json.py", "--md", str(md), "--out", str(out)])
    assert E.main() == 0
    datos = out.read_bytes()
    assert b"\r" not in datos, "el JSON no debe contener CR"
    assert datos.endswith(b"\n"), "el JSON debe terminar en salto de linea"


def test_check_detecta_divergencia_y_archivo_ausente(tmp_path, monkeypatch):
    """--check debe dar ROJO si el JSON no coincide y si no existe."""
    md = tmp_path / "ESQUEMA.md"
    md.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "esquema.json"

    # Archivo ausente -> ROJO
    monkeypatch.setattr(sys, "argv", [
        "esquema_a_json.py", "--md", str(md), "--out", str(out), "--check"])
    assert E.main() == 1, "--check sin archivo debe devolver 1"

    # Archivo que no coincide -> ROJO
    out.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "esquema_a_json.py", "--md", str(md), "--out", str(out), "--check"])
    assert E.main() == 1, "--check con JSON distinto debe devolver 1"

    # Archivo correcto -> VERDE
    monkeypatch.setattr(sys, "argv", [
        "esquema_a_json.py", "--md", str(md), "--out", str(out)])
    assert E.main() == 0
    monkeypatch.setattr(sys, "argv", [
        "esquema_a_json.py", "--md", str(md), "--out", str(out), "--check"])
    assert E.main() == 0, "--check con el JSON correcto debe devolver 0"


def test_generador_escribe_gateway_por_nombre(tmp_path):
    import subprocess
    salida = tmp_path / "out.xml"
    r = subprocess.run(
        [sys.executable, "-I", str(RAIZ / "scripts" / "gen_pfsense_config.py"),
         "--base", str(RAIZ / "respaldos" / "config-default-pfsense-2.7.2.xml"),
         "--out", str(salida), "--password", "sierra2026"],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    import xml.etree.ElementTree as ET
    root = ET.parse(salida).getroot()
    nombres = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    for i in root.findall("./interfaces/*"):
        gw = i.findtext("gateway")
        if gw:
            assert gw in nombres, f"{i.tag}: gateway {gw} no es un nombre"
    assert root.find("./gateways/defaultgw4") is not None, "falta defaultgw4"
    assert root.find("filter_rules") is None, "filter_rules no es seccion de pfSense"


def test_grupos_de_gateway_salen_del_esquema_no_del_orden(tmp_path):
    """Reordenar las filas de la seccion 2 no puede cambiar los grupos.

    Antes los grupos se derivaban del orden de las filas: mover una WAN
    invertia el balanceo y ningun validador lo detectaba.
    """
    import json as _json
    import xml.etree.ElementTree as ET

    esq = _json.loads((RAIZ / "esquema.json").read_text(encoding="utf-8"))
    por_zona = {s["zona"]: s["grupo"] for s in esq["subredes"] if s["grupo"]}
    assert por_zona == {
        "WAN1": "SIERRANET_LOADBALANCE",
        "WAN2": "SIERRANET_LOADBALANCE",
        "WAN3": "SIERRANET_FAILOVER",
    }, f"los grupos del esquema cambiaron: {por_zona}"

    salida = tmp_path / "out.xml"
    r = subprocess.run(
        [sys.executable, "-I", str(RAIZ / "scripts" / "gen_pfsense_config.py"),
         "--base", str(RAIZ / "respaldos" / "config-default-pfsense-2.7.2.xml"),
         "--out", str(salida)],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

    root = ET.parse(salida).getroot()
    grupos = {
        g.findtext("name"): [i.text for i in g.findall("item")]
        for g in root.findall("./gateways/gateway_group")
    }
    assert grupos["SIERRANET_LOADBALANCE"] == ["GW_ISPA|1|", "GW_ISPB|1|"]
    assert grupos["SIERRANET_FAILOVER"] == ["GW_ISPC|1|"]
    assert root.findtext("./gateways/defaultgw4") == "SIERRANET_LOADBALANCE"


def test_el_bloqueo_ssh_es_la_primera_regla(tmp_path):
    """Primera coincidencia gana: los bloqueos deben ir antes que los pass."""
    import xml.etree.ElementTree as ET

    salida = tmp_path / "out.xml"
    r = subprocess.run(
        [sys.executable, "-I", str(RAIZ / "scripts" / "gen_pfsense_config.py"),
         "--base", str(RAIZ / "respaldos" / "config-default-pfsense-2.7.2.xml"),
         "--out", str(salida)],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

    root = ET.parse(salida).getroot()
    reglas = root.findall("./filter/rule")
    assert reglas[0].findtext("type") == "block"
    assert reglas[0].findtext("descr") == "SIERRANET_BLOCK_SSH_RES"
    assert reglas[1].findtext("descr") == "SIERRANET_BLOCK_SSH_NEG"
    # Ninguna regla pass puede aparecer antes que los dos bloqueos
    for i, reg in enumerate(reglas[:2]):
        assert reg.findtext("type") == "block", f"la regla {i} no es block"


def test_descr_de_wan_es_el_del_esquema(tmp_path):
    """El descr de la WAN es WAN1ISPA, no WAN1: el NOC y los docs usan ese."""
    import xml.etree.ElementTree as ET

    salida = tmp_path / "out.xml"
    r = subprocess.run(
        [sys.executable, "-I", str(RAIZ / "scripts" / "gen_pfsense_config.py"),
         "--base", str(RAIZ / "respaldos" / "config-default-pfsense-2.7.2.xml"),
         "--out", str(salida)],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

    root = ET.parse(salida).getroot()
    descrs = {i.tag: i.findtext("descr") for i in root.findall("./interfaces/*")}
    assert descrs["wan"] == "WAN1ISPA"
    assert descrs["wan2"] == "WAN2ISPB"
    assert descrs["wan3"] == "WAN3ISPC"
    # Regla critica: ningun descr lleva separadores
    for tag, d in descrs.items():
        assert not any(c in d for c in "-_. "), f"{tag}: descr {d!r} lleva separador"


def _exportar_a_tmp(tmp_path):
    """Parsea el fixture y exporta en tmp_path, sin tocar los archivos reales."""
    datos = E.parsear(FIXTURE.read_text(encoding="utf-8"))
    E.exportar(datos, tmp_path)
    return tmp_path


def test_exportar_emite_dispositivos_y_clientes_que_verify_ipam_entiende(tmp_path):
    """La exportación no puede dejar a verify_ipam.py sin nada que comprobar.

    verify_ipam.py lee "dispositivos" y "clientes". Si "dispositivos" sale
    vacío, el validador da VERDE en falso. Y si los clientes se repiten en
    las dos listas, los cuenta dos veces y los reporta como duplicados de sí
    mismos. Aquí se comprueba la forma exacta que el validador espera en cada
    clave.
    """
    import json as _json

    _exportar_a_tmp(tmp_path)
    ipam = _json.loads((tmp_path / "configs" / "ipam.json").read_text(encoding="utf-8"))

    assert ipam["dispositivos"], "sin dispositivos verify_ipam valida el vacio"
    disp = ipam["dispositivos"][0]
    for k in ("device", "iface", "ip", "pfx", "rol", "gateway"):
        assert k in disp, f"al dispositivo le falta {k}"
    assert disp["device"] == "PFSENSE"
    assert disp["gateway"] is None, "las LAN no tienen gateway propio"

    assert len(ipam["clientes"]) == 1
    cli = ipam["clientes"][0]
    for k in ("device", "ip", "mac", "plan", "limiter", "puerto", "vlan",
              "segmento_ip", "segmento_pfx"):
        assert k in cli, f"al cliente le falta {k}"
    assert cli["segmento_ip"] == "10.10.10.1"
    assert cli["segmento_pfx"] == 24

    # Los clientes NO se duplican en dispositivos: seria un duplicado falso.
    ips_disp = {d["ip"] for d in ipam["dispositivos"]}
    assert cli["ip"] not in ips_disp, "el cliente aparece tambien como dispositivo"


def test_exportar_csv_con_las_columnas_que_lee_clients_py_y_en_lf(tmp_path):
    """clients.py lee codigo,nombre,plan,vlan,ip,mac y el archivo va en LF."""
    import csv as _csv
    import io

    _exportar_a_tmp(tmp_path)
    crudo = (tmp_path / "configs" / "clientes" / "reservas.csv").read_bytes()
    assert b"\r" not in crudo, "el CSV no debe contener CR"
    assert crudo.endswith(b"\n"), "el CSV debe terminar en salto de linea"
    filas = list(_csv.reader(io.StringIO(crudo.decode("utf-8"))))
    assert filas[0] == ["codigo", "nombre", "plan", "vlan", "ip", "mac"]
    assert filas[1][0] == "C-R01"
    assert filas[1][3] == "10", "la VLAN debe salir sin comillas ni decimales"
