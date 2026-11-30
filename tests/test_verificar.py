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


# --- Tests de los VERDE-en-falso que encontro la revision de la Task 3 -------

def _xml(interfaces="", gateways="", dhcpd="", dnshaper=""):
    return ET.fromstring(
        f"<pfsense><interfaces>{interfaces}</interfaces>"
        f"<gateways>{gateways}</gateways>"
        f"<dhcpd>{dhcpd}</dhcpd>"
        f"<dnshaper>{dnshaper}</dnshaper>"
        f"<filter><rule><type>pass</type></rule></filter></pfsense>")


def test_wan_sin_gateway_es_rojo():
    """C1: una WAN con IP y sin <gateway> dejaba VERDE global."""
    root = _xml(
        interfaces="<wan><enable/><if>em2</if><ipaddr>100.64.10.2</ipaddr>"
                   "<subnet>30</subnet></wan>",
        gateways="<gateway_item><name>GW_ISPA</name>"
                 "<gateway>100.64.10.1</gateway></gateway_item>")
    fallos = V.check_gateway(root, None)
    assert fallos
    assert "ningun <gateway>" in " ".join(fallos)


def test_wan_cruzada_a_otro_gateway_es_rojo():
    """C1b: WAN1 apuntando a GW_ISPB es un nombre valido pero equivocado."""
    esq = {"subredes": [
        {"if_logica": "wan", "cidr": "100.64.10.0/30", "gw_nombre": "GW_ISPA"},
        {"if_logica": "wan2", "cidr": "100.64.20.0/30", "gw_nombre": "GW_ISPB"},
    ]}
    root = _xml(
        interfaces="<wan><enable/><if>em2</if><ipaddr>100.64.10.2</ipaddr>"
                   "<subnet>30</subnet><gateway>GW_ISPB</gateway></wan>",
        gateways="<gateway_item><name>GW_ISPA</name>"
                 "<gateway>100.64.10.1</gateway></gateway_item>"
                 "<gateway_item><name>GW_ISPB</name>"
                 "<gateway>100.64.20.1</gateway></gateway_item>")
    fallos = V.check_gateway(root, esq)
    assert fallos
    assert "GW_ISPB" in " ".join(fallos)


def test_defaultgw_vacio_es_rojo():
    """C2: <defaultgw4/> vacio daba VERDE y no da ruta."""
    root = _xml(gateways="<gateway_item><name>GW_ISPA</name>"
                         "<gateway>100.64.10.1</gateway></gateway_item>"
                         "<defaultgw4/>")
    fallos = V.check_defaultgw(root)
    assert fallos
    assert "vacio" in " ".join(fallos)


def test_defaultgw_que_no_existe_es_rojo():
    """C2b: <defaultgw4>NO_EXISTE</defaultgw4> daba VERDE."""
    root = _xml(gateways="<gateway_item><name>GW_ISPA</name>"
                         "<gateway>100.64.10.1</gateway></gateway_item>"
                         "<defaultgw4>NO_EXISTE</defaultgw4>")
    assert V.check_defaultgw(root)


def test_defaultgw_a_un_grupo_es_verde():
    """El grupo LOADBALANCE es un default valido."""
    root = _xml(gateways="<gateway_item><name>GW_ISPA</name>"
                         "<gateway>100.64.10.1</gateway></gateway_item>"
                         "<gateway_group><name>SIERRANET_LOADBALANCE</name>"
                         "<item>GW_ISPA|1|</item></gateway_group>"
                         "<defaultgw4>SIERRANET_LOADBALANCE</defaultgw4>")
    assert V.check_defaultgw(root) == []


def test_pool_no_confunde_ultimo_octeto_de_otra_subred():
    """C3: una IP de otra subred con el mismo ultimo octeto daba ROJO en falso."""
    root = ET.fromstring(
        "<pfsense><dhcpd><vlan10>"
        "<range><from>10.10.10.100</from><to>10.10.10.150</to></range>"
        "<staticmap><ipaddr>10.10.20.120</ipaddr></staticmap>"
        "</vlan10></dhcpd></pfsense>")
    assert V.check_pool_dhcp(root, None) == []


def test_pool_con_ip_invalida_da_rojo_y_no_revienta():
    """C3b: una IP malformada lanzaba ValueError y tumbaba main()."""
    root = ET.fromstring(
        "<pfsense><dhcpd><vlan10>"
        "<range><from>10.10.10.100</from><to>10.10.10.150</to></range>"
        "<staticmap><ipaddr>foo</ipaddr></staticmap>"
        "</vlan10></dhcpd></pfsense>")
    fallos = V.check_pool_dhcp(root, None)
    assert fallos
    assert "invalida" in " ".join(fallos)


def test_reserva_que_roba_ip_del_router_es_rojo():
    """I2: una reserva con la IP de pfSense daba VERDE."""
    esq = {
        "subredes": [{"ip": "10.10.10.1", "gw_ip": None,
                      "pool_desde": "10.10.10.120", "pool_hasta": "10.10.10.200",
                      "if_logica": "vlan10", "cidr": "10.10.10.0/24"}],
        "clientes": [{"host": "C-R01", "ip": "10.10.10.101",
                      "mac": "02:00:00:00:10:01"}],
        "dns": [],
    }
    root = ET.fromstring(
        '<pfsense><dhcpd><vlan10><staticmap>'
        '<mac>02:00:00:00:10:01</mac><ipaddr>10.10.10.1</ipaddr>'
        '</staticmap></vlan10></dhcpd></pfsense>')
    fallos = V.check_ips_ajenas(root, esq)
    assert fallos
    assert "router o servidor" in " ".join(fallos)


def test_dnshaper_con_tasa_equivocada_es_rojo():
    """I3: un limiter con 999 Gb pasaba como correcto."""
    esq = {"limiters": [{"nombre": "LL_HOGAR", "mbps": 10}]}
    root = ET.fromstring(
        '<pfsense><dnshaper><queue><name>LL_HOGAR</name><number>1</number>'
        '<enabled>on</enabled><bandwidth><item><bw>999</bw>'
        '<bwscale>Gb</bwscale></item></bandwidth></queue></dnshaper></pfsense>')
    fallos = V.check_dnshaper(root, esq)
    assert len(fallos) >= 2, f"esperaba tasa y escala malas, dio {fallos}"
    assert any("999" in f for f in fallos)
    assert any("Mb" in f for f in fallos)


def test_ping_c_multilinea_y_sin_espacio():
    """M1: ping -c1 y la forma multilinea se escapaban."""
    import tempfile
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "a.py").write_text('os.system("ping -c1 h")', encoding="utf-8")
    (d / "b.py").write_text('run(["ping",\n    "-c", "1"])', encoding="utf-8")
    assert len(V.check_ping_c(d)) == 2


def test_vm_de_cloudinit_con_iso_que_no_es_seed_es_rojo(tmp_path, monkeypatch):
    """Task 7: SRV-SERVICIOS montaba seed-noc-v2.iso, que son scripts sueltos.

    Aunque el user-data fuera perfecto, la VM nunca lo habria aplicado.
    """
    import json as _json
    import pycdlib

    iso = tmp_path / "malo.iso"
    c = pycdlib.PyCdlib()
    c.new(interchange_level=3, vol_ident="X", joliet=3, rock_ridge="1.09")
    datos = b"print('hola')\n"
    import io as _io
    c.add_fp(_io.BytesIO(datos), len(datos), "/NOC.;1",
             rr_name="noc.py", joliet_path="/noc.py")
    # write() ANTES de close(): despues del close el objeto no esta inicializado
    c.write(str(iso))
    c.close()

    gns3 = {
        "topology": {
            "nodes": [
                {"name": "SRV-SERVICIOS", "node_type": "qemu",
                 "properties": {"cdrom_image": "malo.iso"}},
            ],
            "links": [],
        }
    }
    falso = tmp_path / "p.gns3"
    falso.write_text(_json.dumps(gns3), encoding="utf-8")

    monkeypatch.setattr(V, "GNS3", falso)
    monkeypatch.setattr(V, "RAIZ", tmp_path)
    (tmp_path / "gns3" / "images").mkdir(parents=True)
    (tmp_path / "gns3" / "images" / "malo.iso").write_bytes(iso.read_bytes())

    fallos = V.check_seeds_cloudinit(None)
    assert fallos
    assert "no contiene user-data" in " ".join(fallos)


# --- Tests de los agujeros que encontro la revision final -------------------

def test_xml_sin_vlans_es_rojo():
    """C1: quitar <vlans> y las interfaces vlan* daba VERDE global."""
    esq = {"subredes": [{"vlan": 10, "ip": "10.10.10.1", "prefijo": 24,
                         "if_logica": "vlan10", "if_fisica": "em8.10",
                         "zona": "Residencial"}]}
    root = ET.fromstring(
        "<pfsense><interfaces>"
        "<wan><ipaddr>100.64.10.2</ipaddr><subnet>30</subnet>"
        "<gateway>GW_ISPA</gateway></wan>"
        "</interfaces></pfsense>")
    fallos = V.check_vlans(root, esq)
    assert fallos
    assert "no hay <vlans>" in " ".join(fallos)


def test_vlan_con_ip_equivocada_es_rojo():
    """C1b: una VLAN con la IP cambiada pasaba."""
    esq = {"subredes": [{"vlan": 40, "ip": "10.10.40.1", "prefijo": 24,
                         "if_logica": "vlan40", "if_fisica": "em8.40",
                         "zona": "Servicios"}]}
    root = ET.fromstring(
        "<pfsense><vlans><vlan><tag>40</tag><if>em8</if></vlan></vlans>"
        "<interfaces><vlan40><ipaddr>10.10.99.1</ipaddr><subnet>24</subnet>"
        "</vlan40></interfaces></pfsense>")
    fallos = V.check_vlans(root, esq)
    assert fallos
    assert "10.10.99.1" in " ".join(fallos)


def test_una_sola_regla_pass_any_es_rojo():
    """I3: sustituir las 18 reglas por un pass any pasaba."""
    esq = {"reglas": [{"orden": i, "descr": f"R{i}", "accion": "block",
                       "interfaz": "vlan10"} for i in range(1, 19)]}
    root = ET.fromstring(
        "<pfsense><filter><rule><type>pass</type><interface>wan</interface>"
        "<descr>cualquiera</descr></rule></filter></pfsense>")
    fallos = V.check_reglas(root, esq)
    assert fallos
    assert "1 reglas" in " ".join(fallos)


def test_bloqueo_despues_de_un_pass_es_rojo():
    """I3b: mover el block debajo del pass lo deja inutil, y pasaba."""
    esq = {"reglas": [
        {"orden": 1, "descr": "PASS", "accion": "pass", "interfaz": "vlan10"},
        {"orden": 2, "descr": "BLOCK", "accion": "block", "interfaz": "vlan10"},
    ]}
    root = ET.fromstring(
        "<pfsense><filter>"
        "<rule><type>pass</type><interface>vlan10</interface>"
        "<descr>PASS</descr></rule>"
        "<rule><type>block</type><interface>vlan10</interface>"
        "<descr>BLOCK</descr></rule>"
        "</filter></pfsense>")
    fallos = V.check_reglas(root, esq)
    assert fallos
    assert "nunca se aplicaria" in " ".join(fallos)


def test_sidecar_md5_viejo_es_rojo(tmp_path, monkeypatch):
    """C4: GNS3 lee el md5 del sidecar .md5sum, no lo calcula.

    Un sidecar viejo hace que GNS3 reescriba el valor viejo en el .gns3 al
    abrir, asi que la correccion nunca converge si no se regenera.
    """
    import hashlib as _h
    import json as _json

    img = tmp_path / "gns3" / "images" / "x.iso"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"contenido real del iso")
    real = _h.md5(img.read_bytes()).hexdigest()
    (img.with_name("x.iso.md5sum")).write_text("0" * 32 + "\n", encoding="utf-8")

    gns3 = {"topology": {"nodes": [{"name": "N", "node_type": "qemu",
             "properties": {"cdrom_image": "x.iso",
                            "cdrom_image_md5sum": real}}], "links": []}}
    falso = tmp_path / "p.gns3"
    falso.write_text(_json.dumps(gns3), encoding="utf-8")

    monkeypatch.setattr(V, "GNS3", falso)
    monkeypatch.setattr(V, "RAIZ", tmp_path)

    fallos = V.check_md5_imagenes(None)
    assert fallos
    assert "sidecar" in " ".join(fallos)


def test_noc_que_hace_ping_sin_zabbix_es_rojo(tmp_path, monkeypatch):
    """El NOC corria en el host y hacia ping a 10.10.30.0/24, que no alcanza.

    Reportaba todo caido con el laboratorio sano. La fuente tiene que ser
    Zabbix, y el NOC debe declarar de donde vienen los datos.
    """
    servers = tmp_path / "configs" / "servidores"
    servers.mkdir(parents=True)
    (servers / "noc.py").write_text(
        'def ping(h):\n    return False\n'
        'INTERFACES = [("VLAN10","em8.10","10.10.10.1")]\n',
        encoding="utf-8")
    monkeypatch.setattr(V, "RAIZ", tmp_path)

    fallos = V.check_noc(None)
    assert fallos
    texto = " ".join(fallos)
    assert "28080" in texto, "debe exigir el reenvio de Zabbix"
    assert "de donde vienen" in texto, "debe exigir que declare la fuente"


def test_noc_con_zabbix_es_verde(tmp_path, monkeypatch):
    servers = tmp_path / "configs" / "servidores"
    servers.mkdir(parents=True)
    (servers / "noc.py").write_text(
        'ZBX_URL = "http://127.0.0.1:28080/api_jsonrpc.php"\n'
        'def ping(h):\n    return False\n'
        'def zbx_sesion():\n    return zbx("user.login", {}), None\n'
        'data = {"fuente": "zabbix"}\n',
        encoding="utf-8")
    monkeypatch.setattr(V, "RAIZ", tmp_path)
    assert V.check_noc(None) == []


# --- SNMP -------------------------------------------------------------------
#
# Contexto del bug (2026-11-30): Zabbix daba timeout contra 10.10.30.1:161 y
# 461 de sus 467 items no habian recibido nunca un dato. La causa no era la
# red: <snmpd> no tenia <bindip>, y sin ese campo bsnmpd solo abre el socket
# local /var/run/snmpd.sock (up.inc:4039-4043). El proceso SI aparece en
# pgrep, por eso el fallo parecia de red y no de configuracion.

ESQ_SNMP = {
    "subredes": [
        {"if_logica": "lan", "zona": "Gestion"},
        {"if_logica": "vlan10", "zona": "Residencial"},
        {"if_logica": "wan", "zona": "WAN1"},
    ],
    "credenciales": [
        {"sistema": "SNMP v2c (comunidad)", "contrasena": "sierra2026"},
    ],
}

SNMPD_OK = ("<pfsense><snmpd><syslocation>SierraNet Culiacan</syslocation>"
            "<rocommunity>sierra2026</rocommunity>"
            "<bindip>lan</bindip><enable></enable></snmpd></pfsense>")


def test_snmp_bien_configurado_es_verde():
    root = ET.fromstring(SNMPD_OK)
    assert V.check_snmp(root, ESQ_SNMP) == []


def test_snmp_sin_bindip_es_rojo():
    """El bug real: el proceso arranca pero no abre UDP/161."""
    root = ET.fromstring(
        "<pfsense><snmpd><rocommunity>sierra2026</rocommunity>"
        "<enable></enable></snmpd></pfsense>")
    fallos = V.check_snmp(root, ESQ_SNMP)
    assert fallos, "sin <bindip> debe dar ROJO"
    texto = " ".join(fallos)
    assert "bindip" in texto
    assert "161" in texto, "el mensaje debe nombrar el puerto que no se abre"


def test_snmp_con_ip_en_vez_de_interfaz_logica_es_rojo():
    """<bindip> guarda 'lan', no '10.10.30.1' ni 'em7'."""
    root = ET.fromstring(
        "<pfsense><snmpd><rocommunity>sierra2026</rocommunity>"
        "<bindip>10.10.30.1</bindip><enable></enable></snmpd></pfsense>")
    fallos = V.check_snmp(root, ESQ_SNMP)
    assert fallos, "una IP en <bindip> debe dar ROJO"
    assert "10.10.30.1" in " ".join(fallos)


def test_snmp_con_comunidad_equivocada_es_rojo():
    root = ET.fromstring(
        "<pfsense><snmpd><rocommunity>public</rocommunity>"
        "<bindip>lan</bindip><enable></enable></snmpd></pfsense>")
    fallos = V.check_snmp(root, ESQ_SNMP)
    assert fallos, "una comunidad distinta a la del esquema debe dar ROJO"
    assert "public" in " ".join(fallos)


def test_snmp_sin_enable_es_rojo():
    root = ET.fromstring(
        "<pfsense><snmpd><rocommunity>sierra2026</rocommunity>"
        "<bindip>lan</bindip></snmpd></pfsense>")
    fallos = V.check_snmp(root, ESQ_SNMP)
    assert fallos, "sin <enable> snmpd no arranca"
    assert "enable" in " ".join(fallos)


def test_snmp_sin_seccion_es_rojo():
    root = ET.fromstring("<pfsense></pfsense>")
    fallos = V.check_snmp(root, ESQ_SNMP)
    assert fallos, "sin <snmpd> no hay SNMP"
    assert "snmpd" in " ".join(fallos)
