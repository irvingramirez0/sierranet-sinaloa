import pathlib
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
