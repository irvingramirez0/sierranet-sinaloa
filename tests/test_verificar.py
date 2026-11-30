import pathlib
import sys
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import verificar_todo as V  # noqa: E402

FIX = RAIZ / "tests" / "fixtures"


def _root(nombre):
    return ET.parse(FIX / nombre).getroot()


def test_gateway_es_ip_y_el_validador_lo_detecta():
    fallos = V.check_gateway(_root("xml_gateway_ip.xml"), None)
    assert fallos, "un gateway con IP debe dar ROJO"
    assert "100.64.10.1" in " ".join(fallos)


def test_gateway_bien_formado_es_verde():
    fallos = V.check_gateway(_root("xml_sin_defaultgw.xml"), None)
    assert fallos == [], f"no esperaba fallos, dio: {fallos}"


def test_falta_defaultgw4_es_rojo():
    fallos = V.check_defaultgw(_root("xml_sin_defaultgw.xml"))
    assert fallos
    assert "defaultgw" in " ".join(fallos).lower()


def test_defaultgw_presente_es_verde():
    fallos = V.check_defaultgw(_root("xml_pipe_anidado.xml"))
    assert fallos == []


def test_pipe_anidado_es_rojo():
    fallos = V.check_dnshaper(_root("xml_pipe_anidado.xml"), None)
    assert fallos
    assert "pipe" in " ".join(fallos).lower()


def test_estatica_dentro_de_pool_es_rojo():
    xml = """<pfsense><dhcpd><vlan10>
      <range><from>10.10.10.100</from><to>10.10.10.150</to></range>
      <staticmap><mac>02:00:00:00:10:01</mac>
        <ipaddr>10.10.10.101</ipaddr></staticmap>
    </vlan10></dhcpd></pfsense>"""
    fallos = V.check_pool_dhcp(ET.fromstring(xml), None)
    assert fallos
    assert "10.10.10.101" in " ".join(fallos)


def test_ping_con_c_en_script_de_windows_es_rojo(tmp_path):
    (tmp_path / "malo.py").write_text(
        'subprocess.run(["ping", "-c", "1", "10.0.0.1"])\n', encoding="utf-8")
    fallos = V.check_ping_c(tmp_path)
    assert fallos
    assert "ping -c" in " ".join(fallos)


def test_ping_con_n_en_script_de_windows_es_verde(tmp_path):
    (tmp_path / "bueno.py").write_text(
        'subprocess.run(["ping", "-n", "1", "-w", "2000", "10.0.0.1"])\n',
        encoding="utf-8")
    assert V.check_ping_c(tmp_path) == []


def test_json_viejo_es_rojo(tmp_path, monkeypatch):
    """Si el .md cambia y el JSON no, el validador debe dar ROJO."""
    md = tmp_path / "ESQUEMA.md"
    md.write_text("## 2. Subredes\n\n| Zona |\n|---|\n| X |\n", encoding="utf-8")
    monkeypatch.setattr(V, "MD", md)
    esq = {"md5": "00000000000000000000000000000000"}
    fallos = V.check_esquema_json_fresco(esq)
    assert fallos, "un JSON con md5 viejo debe dar ROJO"
    assert "esquema_a_json" in " ".join(fallos)


def test_gns3_modificado_es_rojo(tmp_path, monkeypatch):
    """Si el .gns3 tiene menos nodos de los del esquema, es ROJO."""
    import json as _json
    falso = tmp_path / "p.gns3"
    falso.write_text(_json.dumps({"topology": {"nodes": [], "links": []}}),
                     encoding="utf-8")
    monkeypatch.setattr(V, "GNS3", falso)
    fallos = V.check_gns3({"nodos": [], "switch": []})
    assert fallos
    assert any("21" in f for f in fallos)
