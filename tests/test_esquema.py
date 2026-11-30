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


def test_md5_texto_es_estable():
    assert E.md5_texto("hola") == E.md5_texto("hola")
    assert E.md5_texto("hola") != E.md5_texto("hola ")
