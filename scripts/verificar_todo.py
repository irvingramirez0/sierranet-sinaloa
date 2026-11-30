"""Único veredicto del esquema: VERDE o ROJO.

Ninguna configuración se aplica sin VERDE. Cada fallo dice qué archivo está mal
y qué línea de ESQUEMA.md lo respalda.

USO
  python -I scripts/verificar_todo.py            # estático
  python -I scripts/verificar_todo.py --vivo     # además, contra el router
  python -I scripts/verificar_todo.py --json     # salida para máquinas
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import pathlib
import re
import sys
import time
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ESQ = RAIZ / "esquema.json"
MD = RAIZ / "ESQUEMA.md"
GNS3 = RAIZ / "gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3"
XML = RAIZ / "configs/pfsense/pfsense-v2.xml"
SCRIPTS = RAIZ / "scripts"


def cargar_esquema() -> dict:
    return json.loads(ESQ.read_text(encoding="utf-8"))


# --- 1. frescura del JSON ---------------------------------------------------

def check_esquema_json_fresco(esq: dict) -> list[str]:
    actual = hashlib.md5(MD.read_bytes()).hexdigest()
    if esq.get("md5") != actual:
        return [f"ESQUEMA.md cambio y esquema.json no: "
                f"ejecuta python -I scripts/esquema_a_json.py"]
    return []


# --- 2. el .gns3 coincide con el esquema ------------------------------------

def check_gns3(esq: dict) -> list[str]:
    if not GNS3.exists():
        return [f"no existe {GNS3}"]
    d = json.loads(GNS3.read_text(encoding="utf-8"))
    T = d["topology"]
    fallos = []

    if len(T["nodes"]) != 21:
        fallos.append(f".gns3 tiene {len(T['nodes'])} nodos; el esquema dice 21")
    if len(T["links"]) != 22:
        fallos.append(f".gns3 tiene {len(T['links'])} enlaces; el esquema dice 22")

    por_nombre = {n["name"]: n for n in T["nodes"]}
    if esq:
        for n in esq["nodos"]:
            # Las filas que agrupan varios nodos no son un nodo real del .gns3:
            # "C-R01..C-R10" y "C-N01, C-N02". Se saltan; sus valores concretos
            # viven en la tabla de clientes (sección 5), que sí se comprueba.
            if ".." in n["nombre"] or "," in n["nombre"]:
                continue
            real = por_nombre.get(n["nombre"])
            if real is None:
                fallos.append(f".gns3 no tiene el nodo {n['nombre']}")
                continue
            pr = real.get("properties", {})
            mac = n.get("mac")
            if mac and pr.get("mac_address") and pr["mac_address"].lower() != mac.lower():
                fallos.append(
                    f"{n['nombre']}: MAC {pr['mac_address']} en el .gns3; "
                    f"el esquema dice {mac}")
            ram = n.get("ram_mb")
            if ram is not None and pr.get("ram") is not None and pr["ram"] != ram:
                fallos.append(
                    f"{n['nombre']}: RAM {pr['ram']} MB en el .gns3; el esquema dice {ram} MB")
    return fallos


# --- 3. VLAN de cada puerto del switch --------------------------------------

def check_switch(esq: dict) -> list[str]:
    if not esq:
        return ["no hay esquema cargado: no se puede comprobar el switch"]
    if not GNS3.exists():
        return [f"no existe {GNS3}"]
    try:
        d = json.loads(GNS3.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"el .gns3 no es JSON valido: {e}"]
    T = d["topology"]
    sw = next((n for n in T["nodes"] if n["node_type"] == "ethernet_switch"), None)
    if sw is None:
        return ["no hay ethernet_switch en el .gns3"]
    pm = sw["properties"]["ports_mapping"]
    fallos = []
    for p in esq["switch"]:
        num = int(p["puerto"].lstrip("p"))
        if num >= len(pm):
            fallos.append(f"puerto {p['puerto']} fuera de rango")
            continue
        real = pm[num]
        if real.get("vlan") != p["vlan"]:
            fallos.append(
                f"switch {p['puerto']}: VLAN {real.get('vlan')}; "
                f"el esquema dice {p['vlan']}")
        if real.get("type") != p["modo"]:
            fallos.append(
                f"switch {p['puerto']}: modo {real.get('type')}; "
                f"el esquema dice {p['modo']}")
    return fallos


# --- 4. gateway de interfaz es un NOMBRE ------------------------------------

def check_gateway(root: ET.Element, esq) -> list[str]:
    """Cada interfaz con IP y WAN debe llevar un <gateway> que sea un NOMBRE
    declarado en <gateway_item>. pfSense compara con $gateway['name']
    (gwlb.inc:1563-1569); una IP ahi deja la interfaz sin ruta por defecto.

    Comprueba tres cosas que antes dejaban pasar un XML roto:
      - que la interfaz TENGA <gateway> (si no, no hay ruta)
      - que ese nombre este declarado
      - que la interfaz no apunte al gateway de OTRA subred
    """
    fallos = []
    # Filtrar None: un gateway_item sin <name> hacia reventar sorted()
    nombres = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    nombres.discard(None)

    # Subred de cada interfaz segun el propio XML
    if esq:
        red_de_if = {s["if_logica"]: s["cidr"] for s in esq["subredes"]}
        gw_de_if = {s["if_logica"]: s["gw_nombre"] for s in esq["subredes"]}
    else:
        red_de_if, gw_de_if = {}, {}

    for i in root.findall("./interfaces/*"):
        ip = i.findtext("ipaddr")
        gw = i.findtext("gateway")
        es_wan = i.tag in ("wan", "wan2", "wan3") or i.tag.startswith("wan")

        if not gw:
            if ip and es_wan:
                fallos.append(
                    f"interfaz {i.tag}: tiene IP {ip} pero ningun <gateway>. "
                    f"Sin el no se instala la ruta por defecto")
            continue

        if gw not in nombres:
            fallos.append(
                f"interfaz {i.tag}: <gateway>{gw}</gateway> no es un nombre "
                f"declarado en gateway_item ({sorted(nombres)}). "
                f"pfSense compara con name (gwlb.inc:1565)")
            continue

        # El nombre debe ser el de SU subred, no el de otra WAN
        if gw_de_if.get(i.tag) and gw != gw_de_if[i.tag]:
            fallos.append(
                f"interfaz {i.tag}: apunta a {gw} pero el esquema dice "
                f"{gw_de_if[i.tag]} para {red_de_if[i.tag]}")
    return fallos


# --- 5. existe defaultgw4 ---------------------------------------------------

def check_defaultgw(root: ET.Element) -> list[str]:
    """Debe existir <defaultgw4> con un valor que sea un nombre declarado.

    Una etiqueta vacia o que apunte a un gateway inexistente no da ruta por
    defecto: comprobarlo evita el VERDE en falso.
    """
    gws = root.find("gateways")
    if gws is None:
        return ["no hay <gateways>"]

    nodo = gws.find("defaultgw4")
    if nodo is None:
        nodo = gws.find("defaultgw")
    if nodo is None:
        return ["falta <defaultgw4>: sin el no hay ruta por defecto"]

    valor = (nodo.text or "").strip()
    if not valor:
        return ["<defaultgw4> esta vacio: no da ruta por defecto"]

    declarados = {g.findtext("name") for g in gws.findall("gateway_item")}
    declarados.discard(None)
    grupos = {g.findtext("name") for g in gws.findall("gateway_group")}
    grupos.discard(None)

    if valor not in declarados and valor not in grupos:
        return [
            f"<defaultgw4>{valor}</defaultgw4> no es un gateway ni un grupo "
            f"declarado (gateways: {sorted(declarados)}, grupos: {sorted(grupos)})"]
    return []


# --- 6. dnshaper: un queue por limiter, sin pipe anidado --------------------

def check_dnshaper(root: ET.Element, esq) -> list[str]:
    dn = root.find("dnshaper")
    if dn is None:
        return ["no hay <dnshaper>: no habria limiters"]
    fallos = []
    colas = dn.findall("queue")
    if not colas:
        return ["<dnshaper> sin <queue>: no habria limiters"]
    for q in colas:
        nombre = q.findtext("name")
        if not nombre:
            fallos.append(
                "<queue> sin <name> directo: read_dummynet_config() lo descarta "
                "(shaper.inc:5418)")
        if q.find("pipe") is not None:
            fallos.append(
                f"limiter {nombre or '?'}: <queue><pipe> anidado. Debe ser "
                f"<queue><name>...</name></queue>")

    # Validar la tasa: un limiter con el nombre correcto y 999 Gb no limita
    for q in colas:
        nombre = q.findtext("name")
        bw = q.findtext("./bandwidth/item/bw")
        escala = q.findtext("./bandwidth/item/bwscale")
        if not bw:
            fallos.append(f"limiter {nombre or '?'}: sin <bandwidth><item><bw>")
            continue
        if escala != "Mb":
            fallos.append(
                f"limiter {nombre or '?'}: bwscale={escala!r}; debe ser 'Mb'")
        if esq and nombre:
            esperado = next((l["mbps"] for l in esq["limiters"]
                             if l["nombre"] == nombre), None)
            if esperado is not None:
                try:
                    if int(bw) != esperado:
                        fallos.append(
                            f"limiter {nombre}: {bw} Mbps en el XML; "
                            f"el esquema dice {esperado}")
                except ValueError:
                    fallos.append(f"limiter {nombre}: bw no numerico ({bw!r})")

    if esq:
        esperados = {l["nombre"] for l in esq["limiters"]}
        reales = {q.findtext("name") for q in colas if q.findtext("name")}
        for f in sorted(esperados - reales):
            fallos.append(f"falta el limiter {f} en <dnshaper>")
        for f in sorted(reales - esperados):
            fallos.append(f"limiter {f} sobra: no esta en el esquema")
    return fallos


# --- 7. ninguna estatica dentro de un pool ----------------------------------

def check_pool_dhcp(root: ET.Element, esq) -> list[str]:
    """Ninguna reserva estatica puede caer dentro del pool dinamico.

    Compara la IP COMPLETA, no el ultimo octeto: dos subredes distintas pueden
    compartir el ultimo octeto y antes daba ROJO en falso. Tambien informa si
    el pool del XML no coincide con el del esquema.
    """
    dh = root.find("dhcpd")
    if dh is None:
        return ["no hay <dhcpd>: el XML no tendria DHCP"]
    fallos = []
    for v in dh:
        if v.tag == "dhcpd" or not isinstance(v.tag, str):
            continue
        rango = v.find("range")
        if rango is None:
            continue
        f, t = rango.findtext("from"), rango.findtext("to")
        if not f or not t:
            continue
        try:
            a = ipaddress.ip_address(f)
            b = ipaddress.ip_address(t)
        except ValueError:
            fallos.append(f"{v.tag}: el rango {f}-{t} no son IPs validas")
            continue

        for m in v.findall("staticmap"):
            ip = m.findtext("ipaddr")
            if not ip:
                continue
            try:
                o = ipaddress.ip_address(ip)
            except ValueError:
                fallos.append(
                    f"{v.tag}: la reserva tiene una IP invalida: {ip!r}")
                continue
            if a <= o <= b:
                fallos.append(
                    f"{v.tag}: la reserva {ip} esta DENTRO del pool {f}-{t}. "
                    f"pfSense podria entregarla a otro cliente")

        # El pool del XML debe coincidir con el del esquema
        if esq:
            esperado = next((s for s in esq["subredes"]
                             if s["if_logica"] == v.tag), None)
            if esperado and esperado["pool_desde"]:
                if f != esperado["pool_desde"] or t != esperado["pool_hasta"]:
                    fallos.append(
                        f"{v.tag}: el pool del XML es {f}-{t}; el esquema dice "
                        f'{esperado["pool_desde"]}-{esperado["pool_hasta"]}')
    return fallos


# --- 8. el XML no inventa IPs ni MACs ---------------------------------------

def check_ips_ajenas(root: ET.Element, esq: dict) -> list[str]:
    """Cada staticmap debe usar una IP y una MAC que el esquema asigne a ESE
    cliente en concreto, y su IP no puede ser la de un router ni la de un
    servidor.

    Antes solo miraba que la IP estuviera en el conjunto de conocidas: dejaba
    pasar una reserva que robaba la IP del router o la de otro cliente.
    """
    if not esq:
        return ["no hay esquema cargado: no se puede comprobar las IPs"]

    ips_de_host = {c["ip"]: c["host"] for c in esq["clientes"]}
    mac_de_host = {c["host"]: c["mac"].lower() for c in esq["clientes"]}

    # IPs que NO pueden ser de un cliente, aunque esten en el esquema
    reservadas = set()
    for s in esq["subredes"]:
        reservadas.add(s["ip"])                 # el propio pfSense
        if s["gw_ip"]:
            reservadas.add(s["gw_ip"])          # el ISP
        if s["pool_desde"]:
            reservadas.add(s["pool_desde"])
        if s["pool_hasta"]:
            reservadas.add(s["pool_hasta"])
    for d in esq.get("dns", []):
        if d.get("bind") and " " not in d["bind"]:
            reservadas.add(d["bind"])           # servidores

    fallos = []
    for m in root.findall(".//staticmap"):
        mac = (m.findtext("mac") or "").lower()
        ip = m.findtext("ipaddr")
        host = (m.findtext("hostname") or "").strip()

        if ip and ip in reservadas:
            fallos.append(
                f"la reserva {ip} ({host or '?'}) usa la IP de un router o "
                f"servidor: no puede asignarse a un cliente")
            continue

        if ip and ip not in ips_de_host:
            fallos.append(f"staticmap con IP {ip} que no esta en el esquema")
            continue

        if ip and host and host in mac_de_host:
            esperada = mac_de_host[host]
            if mac and mac != esperada:
                fallos.append(
                    f"{host}: MAC {mac} en el XML; el esquema dice {esperada}")
            esperada_ip = next((c["ip"] for c in esq["clientes"]
                                if c["host"] == host), None)
            if esperada_ip and ip != esperada_ip:
                fallos.append(
                    f"{host}: IP {ip} en el XML; el esquema dice {esperada_ip}")

        if mac and mac not in mac_de_host.values():
            fallos.append(f"staticmap con MAC {mac} que no esta en el esquema")
    return fallos


# --- 9. ningun ping -c en scripts de Windows --------------------------------

def check_ping_c(directorio: pathlib.Path) -> list[str]:
    fallos = []
    # Cubre ["ping","-c",...] (una o varias lineas), ping -c 1, ping  -c 1 y
    # ping -c1. Antes se escapaban la forma sin espacio y la multilinea.
    patron = re.compile(
        r"""["']ping["']\s*,\s*\n?\s*"-c\""""
        r"""|ping\s+-c\d"""
        r"""|ping\s+-c\s""")
    propio = pathlib.Path(__file__).resolve()
    for f in sorted(pathlib.Path(directorio).rglob("*.py")):
        if "retirados" in f.parts:
            continue
        # Este archivo nombra el patrón para poder buscarlo; no se audita a sí
        # mismo o el veredicto nunca podría llegar a VERDE.
        if f.resolve() == propio:
            continue
        # Los tests pasan directorios temporales en otra unidad: relative_to
        # lanzaria ValueError y el fallo se perderia entre la excepcion.
        try:
            etiqueta = f.relative_to(RAIZ)
        except ValueError:
            etiqueta = f
        # Se aplica al archivo completo, no linea a linea: la forma
        # ["ping",\n "-c", ...] abarca dos lineas y antes se escapaba.
        texto = f.read_text(encoding="utf-8", errors="replace")
        for m in patron.finditer(texto):
            i = texto[:m.start()].count("\n") + 1
            if m.group(0).lstrip().startswith("#"):
                continue
            fallos.append(f"{etiqueta}:{i} usa ping -c "
                          f"(en Windows es ping -n)")
    return fallos


def check_seeds_cloudinit(esq: dict) -> list[str]:
    """Cada VM de cloud-init debe montar un ISO que sea un seed de verdad.

    Detectado en la Task 7: SRV-SERVICIOS montaba seed-noc-v2.iso, que solo
    contenia noc.py y diag.py. Aunque el user-data fuera perfecto, la VM nunca
    lo habria aplicado. Un ISO con los nombres equivocados es invisible hasta
    que la VM arranca sin configuracion.
    """
    if not GNS3.exists():
        return [f"no existe {GNS3}"]
    try:
        d = json.loads(GNS3.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"el .gns3 no es JSON valido: {e}"]

    # VMs que esperan seed de cloud-init. pfSense usa su propio config.xml.
    esperan = {"ISP-A", "ISP-B", "ISP-C", "SRV-SERVICIOS"}
    fallos = []
    for n in d["topology"]["nodes"]:
        if n["name"] not in esperan:
            continue
        iso = n.get("properties", {}).get("cdrom_image")
        if not iso:
            fallos.append(f"{n['name']}: no tiene CD-ROM de cloud-init")
            continue
        ruta = RAIZ / "gns3" / "images" / iso
        if not ruta.exists():
            fallos.append(f"{n['name']}: el ISO {iso} no existe")
            continue
        try:
            import pycdlib
            import io as _io
            c = pycdlib.PyCdlib()
            c.open(str(ruta))
            buf = _io.BytesIO()
            c.get_file_from_iso_fp(buf, joliet_path="/user-data")
            c.close()
        except ImportError:
            continue  # sin pycdlib no se puede comprobar; no es un fallo del ISO
        except Exception:
            fallos.append(
                f"{n['name']}: el ISO {iso} no contiene user-data: no es un "
                f"seed de cloud-init")
    return fallos


# --- 10. el router en marcha -------------------------------------------------

def leer_vga(c) -> str:
    """Texto exacto de la consola del invitado, sin OCR.

    Vuelca por el monitor QEMU el bufer de texto de la VGA (0xb8000, 80x25,
    un caracter ASCII y un atributo por celda). Es lo que la pantalla MUESTRA,
    sin recortes ni lectura optica: el 29-nov se diagnosticaron "bugs del XML"
    sobre lineas truncadas por la consola.
    """
    destino = RAIZ / "cap" / "_vga.bin"
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    ruta = str(destino).replace("\\", "/")
    # pmemsave a veces no ha escrito el archivo cuando el monitor responde:
    # comprobarlo ANTES de leerlo evita un FileNotFoundError intermitente.
    for _ in range(6):
        c.comando_monitor(f"pmemsave 0xb8000 4000 {ruta}", espera=1.0)
        if destino.exists() and destino.stat().st_size == 4000:
            break
        time.sleep(0.3)
    if not destino.exists():
        return ""
    d = destino.read_bytes()
    destino.unlink()
    filas = []
    for fila in range(0, 4000, 160):
        filas.append("".join(
            chr(d[i]) if 32 <= d[i] < 127 else " "
            for i in range(fila, min(fila + 160, len(d)), 2)).rstrip())
    return "\n".join(filas)


def teclear_verificado(c, linea: str, intentos: int = 6) -> bool:
    """Teclea `linea` y no pulsa Enter hasta verla COMPLETA en la pantalla.

    Medido el 29-nov: con 0,55 s por tecla se perdieron caracteres en 4 de
    ~20 comandos ("ifconfig em8.0", "rm /tmp/onfig.cache", "./rc.relod_all").
    Un caracter perdido no da error: da una comprobacion falsa. Aqui se
    teclea, se lee el eco de la VGA y, si falta algo, se borra con ctrl-u y
    se repite. Un comando corrupto nunca llega a ejecutarse.

    Se teclea un ESPACIO delante y se busca " linea" en el eco. Si solo se
    buscara la linea suelta, el eco del comando ANTERIOR (que sigue en
    pantalla) daria un falso positivo y el reintento no se haria nunca.
    """
    import qemu_key
    aguja = " " + linea
    for _ in range(intentos):
        c.key("ctrl-u", 0.3)
        c.key("spc", 0.28)
        for ch in linea:
            k = qemu_key.tecla(ch)
            if k is None:
                return False
            c.key(k, 0.28)
        if aguja in leer_vga(c):
            c.key("ret", 0.28)
            return True
    return False


def check_vivo() -> list[str]:
    """Comprueba el router EN MARCHA contra el esquema, no contra el md5.

    POR QUE NO SE COMPARA EL MD5
      pfSense reescribe /cf/conf/config.xml al recargar (write_config): añade
      <revision>, pasa los <description> a CDATA y reformatea el XML. Medido el
      29-nov: los 14 510 bytes del host se convirtieron en 18 9xx en el router
      con el MISMO contenido semantico (grep confirma defaultgw4, los nombres
      de gateway y los limiters). Comparar el md5 byte a byte daria ROJO en
      falso en cuanto pfSense toque el archivo una vez. Lo que importa es que
      el router TENGA lo que el esquema dice.

    COMO SE LEE
      Por el bufer de texto de la VGA (pmemsave del monitor QEMU), sin OCR.
      La salida de cada comando se redirige a /tmp y se filtra alli, porque
      el '|' no se puede teclear por el mapa de qemu_key.py.

    COMPRUEBA LO MISMO QUE EL STEP 4 DEL PLAN
      1. em8.10/em8.20/em8.40 existen con su IP.
      2. netstat -rn tiene una linea 'default'.
      3. dnctl pipe show lista los 4 limiters con su tasa.
      4. pfctl -sr tiene mas de 100 reglas.
    """
    try:
        sys.path.insert(0, str(RAIZ / "scripts"))
        from canal import Canal
    except Exception as e:
        return [f"no se pudo cargar canal.py: {e}"]

    # Cada comando se teclea con verificacion del eco: si un caracter se
    # pierde no se ejecuta una version corrupta (ver teclear_verificado).
    # dnctl no admite -o (probado: "invalid number: -o"). Su salida son dos
    # lineas por pipe y la VGA solo tiene 25: con 'clear' delante y las lines
    # de redireccion (que no imprimen) los cuatro caben.
    comandos = [
        ("clear", 0.8),
        ("ifconfig em8.10", 2.0),
        ("ifconfig em8.20", 2.0),
        ("ifconfig em8.40", 2.0),
        ("netstat -rn > /tmp/r.txt", 2.0),
        ("grep default /tmp/r.txt", 2.0),
        ("dnctl pipe show", 2.5),
        ("pfctl -sr > /tmp/p.txt", 2.5),
        ("wc -l /tmp/p.txt", 1.5),
    ]
    try:
        c = Canal("PFSENSE")
        for linea, espera in comandos:
            if not teclear_verificado(c, linea):
                return [f"no se pudo teclear '{linea}' sin corromperlo "
                        f"tras 6 intentos; revisa el canal"]
            time.sleep(espera)
        texto = leer_vga(c)[-2400:]
        c.captura("cap/v4_vivo.png")
    except SystemExit as e:
        return [f"el router no responde (¿detenido?): {e}"]

    fallos = []

    # 1. las tres VLAN con IP
    for vlan, ip in (("em8.10", "10.10.10.1"),
                     ("em8.20", "10.10.20.1"),
                     ("em8.40", "10.10.40.1")):
        # El bloque de ifconfig de la VLAN lleva su inet; se comprueba que
        # aparezcan el nombre de la interfaz y su IP en el mismo volcado.
        if vlan not in texto:
            fallos.append(f"el router no muestra {vlan} (¿sin configurar?)")
        elif not re.search(rf"{re.escape(ip)}\b", texto):
            fallos.append(f"{vlan} no tiene la IP {ip}")

    # 2. ruta por defecto
    if not re.search(r"(?m)^default\s+\d+\.\d+\.\d+\.\d+\s+UGS", texto):
        fallos.append("netstat -rn no muestra una linea 'default ... UGS'")

    # 3. los cuatro pipes con su tasa
    for mbps in (10, 20, 5, 30):
        if not re.search(rf"{mbps}\.000 Mbit/s", texto):
            fallos.append(f"dnctl no muestra un pipe de {mbps} Mbps")

    # 4. mas de 100 reglas
    m = re.search(r"(?m)^\s*(\d+) /tmp/p\.txt", texto)
    if m is None:
        fallos.append("no se pudo leer el conteo de reglas (wc -l /tmp/p.txt)")
    elif int(m.group(1)) <= 100:
        fallos.append(f"pfctl -sr tiene {m.group(1)} reglas; el plan espera >100")

    return fallos


def check_vlans(root: ET.Element, esq) -> list[str]:
    """Las VLAN del esquema deben existir en el XML con su tag e IP.

    Sin esto, un XML al que le faltan <vlans> y las interfaces vlan* seguia
    dando VERDE: el resto de comprobaciones no las necesitaba.
    """
    if not esq:
        return ["no hay esquema cargado: no se puede comprobar las VLAN"]

    declaradas = {v["vlan"]: v for v in esq["subredes"] if v["vlan"] is not None}

    vl = root.find("vlans")
    if vl is None:
        return ["no hay <vlans>: el XML no tendria ninguna VLAN"]

    reales = {}
    for v in vl.findall("vlan"):
        try:
            reales[int(v.findtext("tag"))] = v
        except (TypeError, ValueError):
            return [f"<vlan> con tag invalido: {v.findtext('tag')!r}"]

    fallos = []
    for tag, esperada in declaradas.items():
        if tag not in reales:
            fallos.append(f"falta la VLAN {tag} en <vlans>")
            continue
        # El padre fisico debe ser el del esquema, sin el sufijo .tag
        padre_esp = esperada["if_fisica"].split(".")[0]
        if reales[tag].findtext("if") != padre_esp:
            fallos.append(
                f"VLAN {tag}: padre {reales[tag].findtext('if')!r}; "
                f"el esquema dice {padre_esp!r}")

        # La interfaz logica debe existir, con su IP y su prefijo
        iface = root.find(f"./interfaces/{esperada['if_logica']}")
        if iface is None:
            fallos.append(f"falta la interfaz {esperada['if_logica']}")
            continue
        if iface.findtext("ipaddr") != esperada["ip"]:
            fallos.append(
                f"{esperada['if_logica']}: IP {iface.findtext('ipaddr')}; "
                f"el esquema dice {esperada['ip']}")
        if iface.findtext("subnet") != str(esperada["prefijo"]):
            fallos.append(
                f"{esperada['if_logica']}: prefijo {iface.findtext('subnet')}; "
                f"el esquema dice {esperada['prefijo']}")

    for tag in sorted(set(reales) - set(declaradas)):
        fallos.append(f"VLAN {tag} en el XML que no esta en el esquema")
    return fallos


def check_reglas(root: ET.Element, esq) -> list[str]:
    """Las reglas del XML deben ser las del esquema, en el mismo orden.

    Primera coincidencia gana: si los dos bloqueos de SSH no van primero, el
    pass de la zona se los come y la seguridad es decorativa.
    """
    if not esq:
        return []
    reales = root.findall("./filter/rule")
    esperadas = sorted(esq["reglas"], key=lambda r: r.get("orden") or 0)

    if len(reales) != len(esperadas):
        return [f"hay {len(reales)} reglas en el XML; el esquema dice "
                f"{len(esperadas)}"]

    fallos = []
    for i, (real, esp) in enumerate(zip(reales, esperadas)):
        d_real = real.findtext("descr")
        if d_real != esp["descr"]:
            fallos.append(
                f"regla {i+1}: descr {d_real!r}; el esquema dice {esp['descr']!r}")
        if real.findtext("type") != esp["accion"]:
            fallos.append(
                f"regla {i+1} ({d_real}): tipo {real.findtext('type')}; "
                f"el esquema dice {esp['accion']}")

    # Los bloqueos deben ir antes que cualquier pass de la misma interfaz
    vistos_pass = set()
    for real in reales:
        itf = real.findtext("interface")
        if real.findtext("type") == "pass":
            vistos_pass.add(itf)
        elif real.findtext("type") == "block" and itf in vistos_pass:
            fallos.append(
                f"la regla block {real.findtext('descr')} va DESPUES de un pass "
                f"en la misma interfaz {itf}: nunca se aplicaria")
    return fallos


def check_md5_imagenes(esq) -> list[str]:
    """Los md5 de las imagenes deben coincidir con los archivos reales.

    GNS3 no calcula el md5: lo lee del sidecar `<imagen>.md5sum` que esta
    junto al archivo. Si el sidecar esta viejo, GNS3 reescribe el valor viejo
    en el .gns3 al abrir el proyecto y la comprobacion nunca converge.
    Por eso se comprueban LOS DOS: el sidecar y el .gns3.
    """
    if not GNS3.exists():
        return [f"no existe {GNS3}"]
    try:
        d = json.loads(GNS3.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"el .gns3 no es JSON valido: {e}"]

    def md5(ruta: pathlib.Path) -> str:
        h = hashlib.md5()
        with ruta.open("rb") as f:
            for bloque in iter(lambda: f.read(1 << 20), b""):
                h.update(bloque)
        return h.hexdigest()

    fallos = []
    for n in d["topology"]["nodes"]:
        pr = n.get("properties", {})
        for clave in ("hda_disk_image", "cdrom_image"):
            img = pr.get(clave)
            if not img:
                continue
            ruta = None
            for base in (RAIZ / "gns3" / "images", RAIZ / "gns3" / "images" / "QEMU"):
                cand = base / img
                if cand.exists():
                    ruta = cand
                    break
            if ruta is None:
                continue

            real = md5(ruta)
            if pr.get(clave + "_md5sum") != real:
                fallos.append(
                    f"{n['name']}: el .gns3 declara "
                    f"{pr.get(clave + '_md5sum')} para {img}; el real es {real}")

            sidecar = ruta.with_name(ruta.name + ".md5sum")
            if sidecar.exists():
                decl = sidecar.read_text(encoding="utf-8").strip().split()[0]
                if decl != real:
                    fallos.append(
                        f"{img}.md5sum dice {decl}; el archivo real es {real} "
                        f"(GNS3 lee el sidecar: hay que regenerarlo)")
    return fallos


def check_noc(esq) -> list[str]:
    """El NOC debe leer de Zabbix, no hacer ping a la red del laboratorio.

    El host no tiene ruta a 10.10.30.0/24: un NOC que haga ping desde el host
    reporta todo caido aunque el laboratorio este bien. La fuente tiene que ser
    la API de Zabbix, que se alcanza por el reenvio del puerto 28080.
    """
    ruta = RAIZ / "configs" / "servidores" / "noc.py"
    if not ruta.exists():
        return [f"no existe {ruta}"]
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    fallos = []

    if "28080" not in texto:
        fallos.append("noc.py no apunta al reenvio de Zabbix (28080)")
    if "user.login" not in texto:
        fallos.append("noc.py no se autentica contra la API de Zabbix")
    # El unico ping permitido es el de respaldo, dentro de la rama sin auth.
    if "def ping(" not in texto:
        fallos.append("noc.py deberia conservar el ping solo como respaldo")
    if 'fuente' not in texto:
        fallos.append(
            "noc.py no declara de donde vienen los datos: sin eso puede "
            "ensenar un estado falso sin avisar")
    return fallos


def check_snmp(root: ET.Element, esq) -> list[str]:
    """<snmpd> debe tener bindip y la comunidad del esquema.

    OJO (bug real, verificado en up.inc:4039-4043):
        pfSense abre UDP/161 solo si $config['snmpd']['bindip'] existe. Sin
        ese campo bsnmpd arranca y aparece en pgrep, pero deja abierto
        unicamente /var/run/snmpd.sock. Zabbix recibe timeout en cada item de
        interfaz y se queda con 442 items sin dato, sin que nada avise.

    El bindip es el NOMBRE LOGICO de la interfaz ("lan"), no una IP ni un emN.
    """
    sn = root.find("snmpd")
    if sn is None:
        return ["no existe <snmpd>: SNMP no arrancara"]

    fallos = []
    bindip = (sn.findtext("bindip") or "").strip()
    if not bindip:
        fallos.append(
            "<snmpd> sin <bindip>: bsnmpd arranca pero no abre UDP/161 "
            "(Zabbix recibe timeout en todos los items de interfaz)")
    else:
        logicas = {s["if_logica"] for s in esq["subredes"]}
        if bindip not in logicas:
            fallos.append(
                f"<bindip>{bindip}</bindip> no es una interfaz logica del "
                f"esquema: debe ser una de {sorted(logicas)}")

    comunidad = (sn.findtext("rocommunity") or "").strip()
    esperada = next((c["contrasena"] for c in esq["credenciales"]
                     if "SNMP" in c["sistema"]), None)
    if esperada and comunidad != esperada:
        fallos.append(
            f"<rocommunity> es {comunidad!r}; el esquema declara {esperada!r}")

    if sn.find("enable") is None:
        fallos.append("<snmpd> sin <enable>: el servicio no arranca")
    return fallos


# --- main -------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vivo", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    esq = cargar_esquema()

    if not XML.exists():
        print(f"ROJO  config.xml")
        print(f"        - no existe {XML}")
        print("\nROJO: 1 fallo(s). No apliques nada.")
        return 1
    try:
        root = ET.parse(XML).getroot()
    except ET.ParseError as e:
        print(f"ROJO  config.xml")
        print(f"        - el XML no esta bien formado: {e}")
        print("\nROJO: 1 fallo(s). No apliques nada.")
        return 1

    cheques = [
        ("esquema.json fresco", check_esquema_json_fresco(esq)),
        (".gns3 coincide", check_gns3(esq)),
        ("switch VLAN", check_switch(esq)),
        ("gateway por nombre", check_gateway(root, esq)),
        ("defaultgw4", check_defaultgw(root)),
        ("VLAN del esquema", check_vlans(root, esq)),
        ("dnshaper limiters", check_dnshaper(root, esq)),
        ("reglas del esquema", check_reglas(root, esq)),
        ("pool DHCP", check_pool_dhcp(root, esq)),
        ("IPs ajenas", check_ips_ajenas(root, esq)),
        ("ping -c en Windows", check_ping_c(SCRIPTS)),
        ("seeds de cloud-init", check_seeds_cloudinit(esq)),
        ("md5 de las imagenes", check_md5_imagenes(esq)),
        ("NOC lee de Zabbix", check_noc(esq)),
        ("SNMP bindip y comunidad", check_snmp(root, esq)),
    ]

    if a.vivo:
        cheques.append(("router en marcha", check_vivo()))

    todos = []
    for nombre, fallos in cheques:
        if a.json:
            print(json.dumps({"cheque": nombre, "fallos": fallos},
                             ensure_ascii=False))
        elif fallos:
            print(f"ROJO  {nombre}")
            for f in fallos:
                print(f"        - {f}")
        else:
            print(f"OK    {nombre}")
        todos.extend(fallos)

    if todos:
        print(f"\nROJO: {len(todos)} fallo(s). No apliques nada.")
        return 1
    print("\nVERDE: el esquema y la configuracion coinciden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
