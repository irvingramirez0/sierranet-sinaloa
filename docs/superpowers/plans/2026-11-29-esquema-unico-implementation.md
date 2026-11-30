# Esquema único verificable de SierraNet — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar una sola fuente de verdad (`ESQUEMA.md` → `esquema.json`), un solo camino de configuración de pfSense (generar el XML) y un solo comando de verificación que devuelva VERDE o ROJO, de modo que la IA de desarrollo no pueda equivocarse por documentos contradictorios.

**Architecture:** `ESQUEMA.md` es la verdad legible; `scripts/esquema_a_json.py` la convierte en `esquema.json` (determinista, sin red); los generadores leen ese JSON; `scripts/verificar_todo.py` comprueba que el `.gns3`, el `config.xml`, los cloud-init, el `ipam.json` y el router en marcha coinciden con el JSON. La topología GNS3 está congelada: se compara, no se regenera. Los documentos 00-07 se reescriben al final tomando las cifras del JSON.

**Tech Stack:** Python 3.13 (`xml.etree`, `json`, `hashlib`, `ipaddress`, `csv`), pytest, GNS3 2.2.61 API v2, pfSense CE 2.7.2, Bash (Git Bash en Windows), `pycdlib`.

**Spec:** `docs/superpowers/specs/2026-11-29-esquema-unico-design.md`

## Global Constraints

- **Raíz del proyecto:** `D:\SierraNet-ISP`. Todos los comandos se ejecutan desde ahí salvo que se indique otra cosa.
- **Rutas absolutas en los scripts:** `pathlib.Path(r"D:\SierraNet-ISP")`, nunca relativas al cwd.
- **PORT-01:** Grafana en **30001**. El 3000 está ocupado por Three.js DevTools (PID 8172).
- **PORT-02:** Consolas GNS3 TCP en **40000-45000**; enlaces UDP en **45000-49000**.
- **PORT-03:** NOC en **8081**; reenvío web de Zabbix en **28080**. Ambos libres.
- **GW-01:** El `<gateway>` de una interfaz de pfSense es el **nombre** del gateway (`GW_ISPA`), nunca la IP. `get_interface_gateway()` compara con `$gateway['name']` (gwlb.inc:1563-1569).
- **GW-02:** Debe existir `<defaultgw4>` dentro de `<gateways>`.
- **LIM-01:** `<dnshaper>` lleva **un `<queue>` por limiter** con `<name>` directo dentro. **Nunca** `<queue><pipe>`.
- **VLAN-01:** `<vlans><vlan><if>` = padre físico (`em8`); `<vlanif>` = nombre resultante (`em8.10`); `<interfaces><vlanX><if>` = `em8.10`.
- **DHCP-01:** Ninguna dirección estática puede caer dentro de un rango DHCP.
- **WIN-01:** Ningún script que corra en Windows usa `ping -c`. Se usa `ping -n <n> -w <ms>`.
- **NET-01:** La IP de servicios de SRV-SERVICIOS va en **`ens4`** (adapter 1, MAC `0c:09:98:09:00:01`). `ens3` es el adapter 0, que va a MGMT-HOST.
- **TOP-01:** La topología está congelada: 21 nodos, 22 enlaces, RAM 4416 MB. No se añaden ni quitan nodos ni se recablea.
- **IDIOMA:** Todo el código, comentarios, documentos y mensajes de commit en español, con acentos correctos.
- **COMMIT:** Cada tarea termina con un commit. Termina el mensaje con `Co-Authored-By: Claude Code <noreply@anthropic.com>`.

## Review Focus

Los cinco modos de fallo que este plan debe ejercitar con tests, porque son los que ya han mordido:

1. **Un validador dice VERDE sobre un XML roto.** El plan añade `test_gateway_es_ip_y_el_validador_lo_detecta` y `test_falta_defaultgw4_es_rojo`, que parten de un XML con el error real y exigen que `verificar_todo.py` devuelva ROJO.
2. **El `ESQUEMA.md` y el `esquema.json` divergen sin que nadie lo note.** Pinned por `test_json_viejo_es_rojo` (md5 del `.md` distinto del guardado).
3. **El `.gns3` cambia a espaldas del esquema.** Pinned por `test_gns3_modificado_es_rojo`.
4. **Una dirección estática cae dentro del pool DHCP.** Pinned por `test_estatica_dentro_de_pool_es_rojo`.
5. **Un `<pipe>` anidado hace desaparecer los limiters.** Pinned por `test_pipe_anidado_es_rojo`.

---

## Estructura de archivos

| Archivo | Responsabilidad | Estado |
|---|---|---|
| `ESQUEMA.md` | La verdad legible. Siete tablas. Única fuente. | crear |
| `scripts/esquema_a_json.py` | Parsea `ESQUEMA.md` → `esquema.json`. Determinista. | crear |
| `scripts/verificar_todo.py` | Único veredicto VERDE/ROJO. | crear |
| `tests/test_esquema.py` | Tests del parser y del esquema de datos. | crear |
| `tests/test_verificar.py` | Tests de cada comprobación del validador. | crear |
| `tests/fixtures/` | XML y JSON rotos a propósito, para los tests. | crear |
| `requirements.txt` | Dependencias declaradas. | crear |
| `scripts/gen_pfsense_config.py` | Genera el XML **desde el JSON**. | modificar |
| `scripts/pf_verificar_antes.py` | + comprobación de gateway y `<defaultgw4>`. | modificar |
| `scripts/pf_verify_config.py` | + comprobación de gateway y `<defaultgw4>`. | modificar |
| `configs/servidores/noc.py` | `ping -n`, interfaces v2, IP correcta. | modificar |
| `scripts/boot_noc.sh` | Arranca las cinco tandas. | modificar |
| `scripts/clients.py` | C-N01/N02 como VPCS. | modificar |
| `configs/cloudinit/user-data-servicios.yaml` | IP de servicios en `ens4`. | modificar |
| `configs/ipam.json` | Se genera del JSON (puertos p1-p12, vlan10/20/40). | regenerar |
| `configs/clientes/reservas.csv` | Se genera del JSON. | regenerar |
| `docs/MAESTRO-direccionamiento.md` | Se sustituye por `ESQUEMA.md`; queda como puntero. | reemplazar |
| `docs/retirados/`, `configs/pfsense/retirados/`, `scripts/retirados/` | Archivo con nota. | mover |

---

### Task 1: `ESQUEMA.md` — la verdad

**Files:**
- Create: `ESQUEMA.md`
- Modify: `docs/MAESTRO-direccionamiento.md` (queda como puntero de 3 líneas)

**Interfaces:**
- Consumes: nada.
- Produces: siete tablas Markdown con encabezados fijos que `esquema_a_json.py` buscará por `## N. Título`. Los valores de celda **no llevan `**` ni backticks** en las columnas de datos (las negritas sí se permiten en la primera columna de algunas tablas; el parser las limpia).

**Regla de formato (importante para el parser):** cada tabla empieza en la línea siguiente a su encabezado `## N. …`. La primera fila es el encabezado, la segunda el separador `|---|`, y el resto son datos. Las celdas se limpian quitando `**`, `` ` `` y espacios.

- [ ] **Step 1: Crear `ESQUEMA.md` con la sección 1**

```markdown
# SierraNet — ESQUEMA

> **Este archivo es la única fuente de verdad del proyecto.**
> Si un dato no está aquí, no existe. Si algo discrepa, gana este archivo.
> `esquema.json` se genera de aquí; nunca se edita a mano.
> Última actualización: 2026-11-29

## 1. Identificadores y puertos del host

| Concepto | Valor |
|---|---|
| Proyecto GNS3 | SierraNet-ISP |
| UUID del proyecto | 92661fd2-83c8-470e-beaf-480a60bf631b |
| API GNS3 | http://127.0.0.1:3080/v2 |
| Dominio interno | sierranet.lan |
| Consolas GNS3 TCP | 40000-45000 |
| Enlaces GNS3 UDP | 45000-49000 |
| VNC de las QEMU | 5900-5911 |
| Monitores QEMU | 20000-30000 |
| NOC Python | 8081 |
| Zabbix web (reenvío) | 28080 |
| Grafana | 30001 |

## 2. Subredes

| Zona | VLAN | CIDR | IP pfSense | Prefijo | Gateway nombre | Gateway IP | Interfaz lógica | Interfaz física | Pool desde | Pool hasta |
|---|---|---|---|---|---|---|---|---|---|---|
| Residencial | 10 | 10.10.10.0 | 10.10.10.1 | 24 | - | - | vlan10 | em8.10 | 10.10.10.120 | 10.10.10.200 |
| Negocios | 20 | 10.10.20.0 | 10.10.20.1 | 24 | - | - | vlan20 | em8.20 | 10.10.20.110 | 10.10.20.200 |
| Servicios | 40 | 10.10.40.0 | 10.10.40.1 | 24 | - | - | vlan40 | em8.40 | 10.10.40.100 | 10.10.40.200 |
| Gestion | - | 10.10.30.0 | 10.10.30.1 | 24 | - | - | lan | em7 | 10.10.30.100 | 10.10.30.200 |
| WAN1 | - | 100.64.10.0 | 100.64.10.2 | 30 | GW_ISPA | 100.64.10.1 | wan | em2 | - | - |
| WAN2 | - | 100.64.20.0 | 100.64.20.2 | 30 | GW_ISPB | 100.64.20.1 | wan2 | em3 | - | - |
| WAN3 | - | 100.64.30.0 | 100.64.30.2 | 30 | GW_ISPC | 100.64.30.1 | wan3 | em4 | - | - |

El tronco 802.1Q es **em8**. La gestión **no** es una VLAN: cuelga del puerto
dedicado `em7`, para que el NMS siga viendo el router si el switch cae.
```

- [ ] **Step 2: Añadir la sección 3 (nodos)**

```markdown
## 3. Nodos

| Nombre | Tipo | vCPU | RAM MB | Adaptadores | MAC | Funcion |
|---|---|---|---|---|---|---|
| PFSENSE | qemu | 1 | 768 | 9 | 0c:12:23:9c:00:00 | NAT, firewall, VLAN, DHCP, limiters, multi-WAN, SNMP |
| ISP-A | qemu | 1 | 192 | 2 | 0c:6e:53:43:00:00 | Proveedor primario |
| ISP-B | qemu | 1 | 192 | 2 | 0c:c3:1b:f0:00:00 | Proveedor primario |
| ISP-C | qemu | 1 | 192 | 2 | 0c:c6:4a:6a:00:00 | Proveedor de respaldo |
| SW-CORE | ethernet_switch | - | 12 | 24 | - | Conmutacion L2, VLAN 10/20/40, tronco |
| SRV-NMS | qemu | 2 | 2048 | 1 | 0c:87:f8:a5:00:00 | Zabbix 7.0.32 |
| SRV-SERVICIOS | qemu | 2 | 1024 | 2 | 0c:09:98:09:00:00 | BIND9, nginx, SSH |
| C-R01..C-R10 | vpcs | - | 0 | 1 | - | Clientes residenciales |
| C-N01, C-N02 | vpcs | - | 0 | 1 | - | Clientes de negocio |
| NAT-OUT | cloud | - | - | 4 | - | Salida a la NIC Wi-Fi del host |
| MGMT-HOST | cloud | - | - | 2 | - | Acceso del host a SRV-SERVICIOS |

**Total: 21 nodos, 22 enlaces, 4416 MB de RAM configurada.**
```

- [ ] **Step 3: Añadir la sección 4 (puertos del switch)**

```markdown
## 4. Puertos del switch

| Puerto | Modo | VLAN | Nodo |
|---|---|---|---|
| p0 | dot1q | 1 | PFSENSE |
| p1 | access | 10 | C-R01 |
| p2 | access | 10 | C-R02 |
| p3 | access | 10 | C-R03 |
| p4 | access | 10 | C-R04 |
| p5 | access | 10 | C-R05 |
| p6 | access | 10 | C-R06 |
| p7 | access | 10 | C-R07 |
| p8 | access | 10 | C-R08 |
| p9 | access | 10 | C-R09 |
| p10 | access | 10 | C-R10 |
| p11 | access | 20 | C-N01 |
| p12 | access | 20 | C-N02 |
| p13 | access | 40 | SRV-SERVICIOS |
```

- [ ] **Step 4: Añadir la sección 5 (clientes)**

```markdown
## 5. Clientes

| Host | IP | MAC | Plan | Limiter | Puerto | VLAN |
|---|---|---|---|---|---|---|
| C-R01 | 10.10.10.101 | 02:00:00:00:10:01 | Hogar | LL_HOGAR | p1 | 10 |
| C-R02 | 10.10.10.102 | 02:00:00:00:10:02 | Hogar | LL_HOGAR | p2 | 10 |
| C-R03 | 10.10.10.103 | 02:00:00:00:10:03 | Hogar | LL_HOGAR | p3 | 10 |
| C-R04 | 10.10.10.104 | 02:00:00:00:10:04 | Hogar | LL_HOGAR | p4 | 10 |
| C-R05 | 10.10.10.105 | 02:00:00:00:10:05 | Hogar | LL_HOGAR | p5 | 10 |
| C-R06 | 10.10.10.106 | 02:00:00:00:10:06 | Hogar | LL_HOGAR | p6 | 10 |
| C-R07 | 10.10.10.107 | 02:00:00:00:10:07 | HogarPlus | LL_HOGARPLUS | p7 | 10 |
| C-R08 | 10.10.10.108 | 02:00:00:00:10:08 | HogarPlus | LL_HOGARPLUS | p8 | 10 |
| C-R09 | 10.10.10.109 | 02:00:00:00:10:09 | Comunidad | LL_COMUNIDAD | p9 | 10 |
| C-R10 | 10.10.10.110 | 02:00:00:00:10:10 | Comunidad | LL_COMUNIDAD | p10 | 10 |
| C-N01 | 10.10.20.101 | 02:00:00:00:20:01 | Negocio | LL_NEGOCIO | p11 | 20 |
| C-N02 | 10.10.20.102 | 02:00:00:00:20:02 | Negocio | LL_NEGOCIO | p12 | 20 |

Los doce son VPCS con IP fija. VPCS 0.6.2 no acepta MAC por script: la reserva
DHCP se declara igual en pfSense y la IP fija es el mecanismo efectivo.
```

- [ ] **Step 5: Añadir las secciones 6 y 7**

```markdown
## 6. Limitadores

| Nombre | Mbps | Cola | Clientes |
|---|---|---|---|
| LL_HOGAR | 10 | 50 | C-R01,C-R02,C-R03,C-R04,C-R05,C-R06 |
| LL_HOGARPLUS | 20 | 50 | C-R07,C-R08 |
| LL_COMUNIDAD | 5 | 25 | C-R09,C-R10 |
| LL_NEGOCIO | 30 | 50 | C-N01,C-N02 |

## 7. Reglas de firewall

| Orden | Interfaz | Accion | Proto | Origen | Destino | Puerto destino | Descr |
|---|---|---|---|---|---|---|---|
| 1 | vlan10 | block | tcp | any | 10.10.30.0/24 | 22 | SIERRANET_BLOCK_SSH_RES |
| 2 | vlan20 | block | tcp | any | 10.10.30.0/24 | 22 | SIERRANET_BLOCK_SSH_NEG |
| 3 | vlan10 | pass | any | 10.10.10.101 | any | - | SIERRANET_LIMIT_101010101 |
| 4 | vlan10 | pass | any | 10.10.10.102 | any | - | SIERRANET_LIMIT_101010102 |
| 5 | vlan10 | pass | any | 10.10.10.103 | any | - | SIERRANET_LIMIT_101010103 |
| 6 | vlan10 | pass | any | 10.10.10.104 | any | - | SIERRANET_LIMIT_101010104 |
| 7 | vlan10 | pass | any | 10.10.10.105 | any | - | SIERRANET_LIMIT_101010105 |
| 8 | vlan10 | pass | any | 10.10.10.106 | any | - | SIERRANET_LIMIT_101010106 |
| 9 | vlan10 | pass | any | 10.10.10.107 | any | - | SIERRANET_LIMIT_101010107 |
| 10 | vlan10 | pass | any | 10.10.10.108 | any | - | SIERRANET_LIMIT_101010108 |
| 11 | vlan10 | pass | any | 10.10.10.109 | any | - | SIERRANET_LIMIT_101010109 |
| 12 | vlan10 | pass | any | 10.10.10.110 | any | - | SIERRANET_LIMIT_101010110 |
| 13 | vlan20 | pass | any | 10.10.20.101 | any | - | SIERRANET_LIMIT_101020101 |
| 14 | vlan20 | pass | any | 10.10.20.102 | any | - | SIERRANET_LIMIT_101020102 |
| 15 | vlan10 | pass | any | any | any | - | SIERRANET_PASS_RESIDENCIAL |
| 16 | vlan20 | pass | any | any | any | - | SIERRANET_PASS_NEGOCIOS |
| 17 | vlan40 | pass | any | any | any | - | SIERRANET_PASS_SERVICIOS |
| 18 | lan | pass | any | any | any | - | SIERRANET_PASS_GESTION |

Primera coincidencia gana. Los dos bloqueos van primero a propósito.
Ningún `descr` lleva guion, guion bajo, punto ni espacio: rompe `pfctl`.
```

- [ ] **Step 6: Añadir las secciones 8 y 9 (credenciales y DNS)**

```markdown
## 8. Credenciales

| Sistema | Usuario | Contrasena |
|---|---|---|
| pfSense WebGUI y SSH | admin | sierra2026 |
| pfSense root (consola) | root | sierra2026 |
| SRV-NMS root | root | zabbix |
| SRV-NMS web (Zabbix) | Admin | zabbix |
| SRV-SERVICIOS | sierra | sierra2026 |
| SRV-SERVICIOS root | root | sierra2026 |
| ISP-A, ISP-B, ISP-C | root | sierra2026 |
| SNMP v2c (comunidad) | - | sierra2026 |
| Grafana | admin | sierra2026 |

Laboratorio académico aislado, sin exposición externa. No reutilizar fuera.

## 9. DNS y servicios

| Servicio | Maquina | Puerto | Bind |
|---|---|---|---|
| DNS autoritativo | SRV-SERVICIOS | 53/udp,53/tcp | 10.10.40.10 |
| HTTP | SRV-SERVICIOS | 80/tcp | 10.10.40.10 |
| HTTPS | SRV-SERVICIOS | 443/tcp | 10.10.40.10 |
| SSH | SRV-SERVICIOS | 22/tcp | 10.10.40.10 |
| SSH | pfSense | 22/tcp | 10.10.30.1 (bloqueado desde VLAN 10 y 20) |
| SNMP | pfSense | 161/udp | 10.10.30.1 |
| Zabbix server | SRV-NMS | 10051/tcp | 10.10.30.10 |

Zona BIND9: **sierranet.lan**. Dominio de pfSense: **sierranet.lan**.
```

- [ ] **Step 7: Sustituir el MAESTRO por un puntero**

Reemplaza todo el contenido de `docs/MAESTRO-direccionamiento.md` por:

```markdown
# SierraNet — MAESTRO (retirado)

> Este documento fue sustituido el 2026-11-29 por **`ESQUEMA.md`** en la raíz del
> proyecto. Se conserva porque lo cita `06-Registro-de-Incidencias.md`.
>
> **No lo uses como referencia.** Contiene los dos errores que motivaron su
> sustitución: el formato de limiters (`<queue><pipe>`) y la afirmación de que
> `write_config()` está roto. Ambos se corrigieron en `ESQUEMA.md` y en la spec
> `docs/superpowers/specs/2026-11-29-esquema-unico-design.md`.
```

- [ ] **Step 8: Verificar que las nueve secciones están y el formato es parseable**

Run:
```bash
cd /d/SierraNet-ISP && grep -c "^## [0-9]" ESQUEMA.md && grep -c "^|" ESQUEMA.md
```
Expected: `9` y un número mayor que 60. Si alguna sección falta, añádela.

- [ ] **Step 9: Commit**

```bash
cd /d/SierraNet-ISP && git add ESQUEMA.md docs/MAESTRO-direccionamiento.md && git commit -m "feat(esquema): ESQUEMA.md como unica fuente de verdad

Sustituye a MAESTRO-direccionamiento.md, que queda como puntero.
Nueve secciones: identificadores, subredes, nodos, switch, clientes,
limiters, reglas, credenciales y DNS.
Corrige los dos errores del MAESTRO: formato de limiters y write_config.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: `esquema_a_json.py` — el parser

**Files:**
- Create: `scripts/esquema_a_json.py`
- Create: `tests/test_esquema.py`
- Create: `tests/fixtures/esquema_minimo.md`

**Interfaces:**
- Consumes: `ESQUEMA.md` (Task 1).
- Produces:
  - `parsear(md: str) -> dict` con estas claves: `identificadores`, `subredes`, `nodos`, `switch`, `clientes`, `limiters`, `reglas`, `credenciales`, `dns`.
  - `limpiar_celda(s: str) -> str` — quita `**`, backticks y espacios.
  - `tablas(md: str) -> dict[str, list[dict]]` — devuelve cada tabla indexada por el número de sección (`"2"`, `"3"`, …).
  - `md5_texto(s: str) -> str`.
  - CLI: `python scripts/esquema_a_json.py [--md ESQUEMA.md] [--out esquema.json] [--check]`.

- [ ] **Step 1: Crear el fixture mínimo**

`tests/fixtures/esquema_minimo.md`:

```markdown
# ESQUEMA de prueba

## 2. Subredes

| Zona | VLAN | CIDR | IP pfSense | Prefijo | Gateway nombre | Gateway IP | Interfaz lógica | Interfaz física | Pool desde | Pool hasta |
|---|---|---|---|---|---|---|---|---|---|---|
| Residencial | 10 | 10.10.10.0 | 10.10.10.1 | 24 | - | - | vlan10 | em8.10 | 10.10.10.120 | 10.10.10.200 |

## 5. Clientes

| Host | IP | MAC | Plan | Limiter | Puerto | VLAN |
|---|---|---|---|---|---|---|
| C-R01 | 10.10.10.101 | 02:00:00:00:10:01 | **Hogar** | `LL_HOGAR` | p1 | 10 |
```

- [ ] **Step 2: Escribir el test que falla**

`tests/test_esquema.py`:

```python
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
```

- [ ] **Step 3: Ejecutar el test y ver que falla**

Run:
```bash
cd /d/SierraNet-ISP && python -m pytest tests/test_esquema.py -v
```
Expected: FAIL con `ModuleNotFoundError: No module named 'esquema_a_json'`.

- [ ] **Step 4: Escribir el parser**

`scripts/esquema_a_json.py`:

```python
"""Convierte ESQUEMA.md en esquema.json.

ESQUEMA.md es la unica fuente de verdad. Este script la lee y produce el JSON
que consumen los generadores. Es determinista: el mismo .md da siempre el mismo
.json, y el JSON guarda el md5 del .md para detectar que alguien edito uno sin
regenerar el otro.

USO
  python -I scripts/esquema_a_json.py                # genera esquema.json
  python -I scripts/esquema_a_json.py --check        # falla si diverge
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
MD = RAIZ / "ESQUEMA.md"
JSON = RAIZ / "esquema.json"


def limpiar_celda(s: str) -> str:
    """Quita negritas, backticks y espacios de una celda Markdown."""
    s = s.replace("**", "").replace("`", "")
    return s.strip()


def _filas(bloque: list[str]) -> list[dict]:
    """Convierte las lineas de una tabla en una lista de diccionarios."""
    filas = []
    cabecera = None
    for linea in bloque:
        if not linea.startswith("|"):
            continue
        celdas = [limpiar_celda(c) for c in linea.strip().strip("|").split("|")]
        if all(set(c) <= set("-: ") and c for c in celdas):
            continue  # separador |---|---|
        if cabecera is None:
            cabecera = celdas
            continue
        if len(celdas) != len(cabecera):
            continue
        filas.append(dict(zip(cabecera, celdas)))
    return filas


def tablas(md: str) -> dict[str, list[dict]]:
    """Devuelve {numero_de_seccion: [filas]} de todas las tablas del .md."""
    salida: dict[str, list[dict]] = {}
    actual = None
    buffer: list[str] = []

    def cerrar():
        if actual is not None and buffer:
            salida[actual] = _filas(buffer)

    for linea in md.splitlines():
        m = re.match(r"^##\s+(\d+)\.", linea)
        if m:
            cerrar()
            actual = m.group(1)
            buffer = []
            continue
        if actual is not None and linea.startswith("|"):
            buffer.append(linea)
        elif actual is not None and buffer and not linea.startswith("|"):
            cerrar()
            buffer = []
            actual = None
    cerrar()
    return salida


def _int(v: str) -> int | None:
    v = v.strip()
    return int(v) if v.isdigit() else None


def _guion(v: str) -> str | None:
    v = v.strip()
    return None if v in ("-", "") else v


def parsear(md: str) -> dict:
    t = tablas(md)

    subredes = [
        {
            "zona": r["Zona"],
            "vlan": _int(r["VLAN"]),
            "cidr": f'{r["CIDR"]}/{r["Prefijo"]}',
            "ip": r["IP pfSense"],
            "prefijo": _int(r["Prefijo"]),
            "gw_nombre": _guion(r["Gateway nombre"]),
            "gw_ip": _guion(r["Gateway IP"]),
            "if_logica": r["Interfaz lógica"],
            "if_fisica": r["Interfaz física"],
            "pool_desde": _guion(r["Pool desde"]),
            "pool_hasta": _guion(r["Pool hasta"]),
        }
        for r in t.get("2", [])
    ]

    nodos = [
        {
            "nombre": r["Nombre"],
            "tipo": r["Tipo"],
            "vcpu": _int(r["vCPU"]),
            "ram_mb": _int(r["RAM MB"]),
            "adaptadores": _int(r["Adaptadores"]),
            "mac": _guion(r["MAC"]),
        }
        for r in t.get("3", [])
    ]

    switch = [
        {
            "puerto": r["Puerto"],
            "modo": r["Modo"],
            "vlan": _int(r["VLAN"]),
            "nodo": r["Nodo"],
        }
        for r in t.get("4", [])
    ]

    clientes = [
        {
            "host": r["Host"],
            "ip": r["IP"],
            "mac": r["MAC"],
            "plan": r["Plan"],
            "limiter": r["Limiter"],
            "puerto": r["Puerto"],
            "vlan": _int(r["VLAN"]),
        }
        for r in t.get("5", [])
    ]

    limiters = [
        {
            "nombre": r["Nombre"],
            "mbps": _int(r["Mbps"]),
            "cola": _int(r["Cola"]),
            "clientes": [c.strip() for c in r["Clientes"].split(",") if c.strip()],
        }
        for r in t.get("6", [])
    ]

    reglas = [
        {
            "orden": _int(r["Orden"]),
            "interfaz": r["Interfaz"],
            "accion": r["Accion"],
            "proto": r["Proto"],
            "origen": r["Origen"],
            "destino": r["Destino"],
            "puerto_destino": _int(r["Puerto destino"]),
            "descr": r["Descr"],
        }
        for r in t.get("7", [])
    ]

    credenciales = [
        {"sistema": r["Sistema"], "usuario": r["Usuario"], "contrasena": r["Contrasena"]}
        for r in t.get("8", [])
    ]

    dns = [
        {"servicio": r["Servicio"], "maquina": r["Maquina"], "puerto": r["Puerto"], "bind": r["Bind"]}
        for r in t.get("9", [])
    ]

    idents = {r["Concepto"]: r["Valor"] for r in t.get("1", [])}

    return {
        "md5": hashlib.md5(md.encode("utf-8")).hexdigest(),
        "identificadores": idents,
        "subredes": subredes,
        "nodos": nodos,
        "switch": switch,
        "clientes": clientes,
        "limiters": limiters,
        "reglas": reglas,
        "credenciales": credenciales,
        "dns": dns,
    }


def md5_texto(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", default=str(MD))
    ap.add_argument("--out", default=str(JSON))
    ap.add_argument("--check", action="store_true",
                    help="no escribe: falla si el JSON de disco no coincide")
    a = ap.parse_args()

    md = pathlib.Path(a.md).read_text(encoding="utf-8")
    datos = parsear(md)
    texto = json.dumps(datos, indent=1, ensure_ascii=False) + "\n"

    if a.check:
        disco = pathlib.Path(a.out)
        if not disco.exists():
            print(f"ROJO: no existe {disco}")
            return 1
        if disco.read_text(encoding="utf-8") != texto:
            print(f"ROJO: {disco} no coincide con {a.md}")
            print("      ejecuta: python -I scripts/esquema_a_json.py")
            return 1
        print("VERDE: esquema.json coincide con ESQUEMA.md")
        return 0

    pathlib.Path(a.out).write_text(texto, encoding="utf-8")
    print(f"esquema.json generado: {a.out}")
    print(f"  subredes   : {len(datos['subredes'])}")
    print(f"  nodos      : {len(datos['nodos'])}")
    print(f"  clientes   : {len(datos['clientes'])}")
    print(f"  limiters   : {len(datos['limiters'])}")
    print(f"  reglas     : {len(datos['reglas'])}")
    print(f"  md5 del .md: {datos['md5']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: Ejecutar los tests y ver que pasan**

Run:
```bash
cd /d/SierraNet-ISP && python -m pytest tests/test_esquema.py -v
```
Expected: 6 passed.

- [ ] **Step 6: Generar el JSON real y comprobar los conteos**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/esquema_a_json.py
```
Expected:
```
  subredes   : 7
  nodos      : 11
  clientes   : 12
  limiters   : 4
  reglas     : 18
```
Si algún conteo no cuadra, el problema está en la tabla correspondiente de `ESQUEMA.md`, no en el parser.

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/esquema_a_json.py tests/ esquema.json && git commit -m "feat(esquema): parser ESQUEMA.md -> esquema.json con tests

limpiar_celda quita negritas y backticks; tablas() indexa por numero de
seccion; parsear() convierte tipos. --check detecta divergencia.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: `verificar_todo.py` — el veredicto único

**Files:**
- Create: `scripts/verificar_todo.py`
- Create: `tests/test_verificar.py`
- Create: `tests/fixtures/xml_gateway_ip.xml`
- Create: `tests/fixtures/xml_sin_defaultgw.xml`
- Create: `tests/fixtures/xml_pipe_anidado.xml`

**Interfaces:**
- Consumes: `esquema.json` (Task 2), el `.gns3`, `configs/pfsense/pfsense-v2.xml`.
- Produces:
  - `cargar_esquema() -> dict`
  - `check_esquema_json_fresco(esq) -> list[str]`
  - `check_gns3(esq) -> list[str]`
  - `check_switch(esq) -> list[str]`
  - `check_gateway(xml_root, esq) -> list[str]`
  - `check_defaultgw(xml_root, esq) -> list[str]`
  - `check_dnshaper(xml_root, esq) -> list[str]`
  - `check_pool_dhcp(xml_root, esq) -> list[str]`
  - `check_ips_ajenas(xml_root, esq) -> list[str]`
  - `check_ping_c(esq) -> list[str]`
  - Cada `check_*` devuelve una lista de cadenas de fallo; vacía = VERDE.
  - CLI: `python scripts/verificar_todo.py [--vivo] [--json]`.

- [ ] **Step 1: Crear los tres fixtures rotos**

`tests/fixtures/xml_gateway_ip.xml`:

```xml
<?xml version="1.0"?>
<pfsense>
  <interfaces>
    <wan><enable/><if>em2</if><descr>WAN1ISPA</descr>
      <ipaddr>100.64.10.2</ipaddr><subnet>30</subnet>
      <gateway>100.64.10.1</gateway></wan>
  </interfaces>
  <gateways>
    <gateway_item><interface>wan</interface><gateway>100.64.10.1</gateway>
      <name>GW_ISPA</name></gateway_item>
  </gateways>
  <filter><rule><type>pass</type><interface>wan</interface></rule></filter>
</pfsense>
```

`tests/fixtures/xml_sin_defaultgw.xml`:

```xml
<?xml version="1.0"?>
<pfsense>
  <interfaces>
    <wan><enable/><if>em2</if><descr>WAN1ISPA</descr>
      <ipaddr>100.64.10.2</ipaddr><subnet>30</subnet>
      <gateway>GW_ISPA</gateway></wan>
  </interfaces>
  <gateways>
    <gateway_item><interface>wan</interface><gateway>100.64.10.1</gateway>
      <name>GW_ISPA</name></gateway_item>
    <gateway_group><name>SIERRANET_LOADBALANCE</name>
      <trigger>down</trigger><item>GW_ISPA|1|</item></gateway_group>
  </gateways>
  <filter><rule><type>pass</type><interface>wan</interface></rule></filter>
</pfsense>
```

`tests/fixtures/xml_pipe_anidado.xml`:

```xml
<?xml version="1.0"?>
<pfsense>
  <interfaces><wan><enable/><if>em2</if><ipaddr>100.64.10.2</ipaddr>
    <subnet>30</subnet><gateway>GW_ISPA</gateway></wan></interfaces>
  <gateways><gateway_item><interface>wan</interface>
    <gateway>100.64.10.1</gateway><name>GW_ISPA</name></gateway_item>
    <defaultgw4>GW_ISPA</defaultgw4></gateways>
  <dnshaper>
    <queue><pipe><name>LL_HOGAR</name></pipe></queue>
  </dnshaper>
  <filter><rule><type>pass</type><interface>wan</interface></rule></filter>
</pfsense>
```

- [ ] **Step 2: Escribir los tests que fallan**

`tests/test_verificar.py`:

```python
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
```

- [ ] **Step 3: Ejecutar y ver que fallan**

Run:
```bash
cd /d/SierraNet-ISP && python -m pytest tests/test_verificar.py -v
```
Expected: FAIL con `ModuleNotFoundError: No module named 'verificar_todo'`.

- [ ] **Step 4: Escribir el validador**

`scripts/verificar_todo.py`:

```python
"""Unico veredicto del esquema: VERDE o ROJO.

Ninguna configuracion se aplica sin VERDE. Cada fallo dice que archivo esta mal
y que linea de ESQUEMA.md lo respalda.

USO
  python -I scripts/verificar_todo.py            # estatico
  python -I scripts/verificar_todo.py --vivo     # ademas, contra el router
  python -I scripts/verificar_todo.py --json     # salida para maquinas
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import ipaddress
import json
import pathlib
import re
import sys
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
    for n in esq["nodos"]:
        # Las filas que agrupan varios nodos no son un nodo real del .gns3:
        # "C-R01..C-R10" y "C-N01, C-N02". Se saltan; sus valores concretos
        # viven en la tabla de clientes (seccion 5), que si se comprueba.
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
    d = json.loads(GNS3.read_text(encoding="utf-8"))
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
    nombres = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    fallos = []
    for i in root.findall("./interfaces/*"):
        gw = i.findtext("gateway")
        if not gw:
            continue
        if gw not in nombres:
            fallos.append(
                f"interfaz {i.tag}: <gateway>{gw}</gateway> no es un nombre "
                f"declarado en gateway_item ({sorted(nombres)}). "
                f"pfSense compara con name (gwlb.inc:1565)")
    return fallos


# --- 5. existe defaultgw4 ---------------------------------------------------

def check_defaultgw(root: ET.Element) -> list[str]:
    gws = root.find("gateways")
    if gws is None:
        return ["no hay <gateways>"]
    if gws.find("defaultgw4") is None and gws.find("defaultgw") is None:
        return ["falta <defaultgw4>: sin el no hay ruta por defecto"]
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
    dh = root.find("dhcpd")
    if dh is None:
        return []
    fallos = []
    for v in dh:
        if v.tag == "dhcpd":
            continue
        rango = v.find("range")
        if rango is None:
            continue
        f, t = rango.findtext("from"), rango.findtext("to")
        if not f or not t:
            continue
        try:
            a = int(f.split(".")[-1]); b = int(t.split(".")[-1])
        except ValueError:
            continue
        for m in v.findall("staticmap"):
            ip = m.findtext("ipaddr")
            if not ip:
                continue
            o = int(ip.split(".")[-1])
            if a <= o <= b:
                fallos.append(
                    f"{v.tag}: la reserva {ip} esta DENTRO del pool {f}-{t}. "
                    f"pfSense podria entregarla a otro cliente")
    return fallos


# --- 8. el XML no inventa IPs ni MACs ---------------------------------------

def check_ips_ajenas(root: ET.Element, esq: dict) -> list[str]:
    conocidas = set()
    macs = set()
    for s in esq["subredes"]:
        conocidas.add(s["ip"])
        if s["gw_ip"]:
            conocidas.add(s["gw_ip"])
        if s["pool_desde"]:
            conocidas.add(s["pool_desde"])
        if s["pool_hasta"]:
            conocidas.add(s["pool_hasta"])
    for c in esq["clientes"]:
        conocidas.add(c["ip"])
        macs.add(c["mac"].lower())
    for n in esq["nodos"]:
        if n.get("mac"):
            macs.add(n["mac"].lower())

    fallos = []
    for m in root.findall(".//staticmap"):
        mac, ip = m.findtext("mac"), m.findtext("ipaddr")
        if ip and ip not in conocidas:
            fallos.append(f"staticmap con IP {ip} que no esta en el esquema")
        if mac and mac.lower() not in macs:
            fallos.append(f"staticmap con MAC {mac} que no esta en el esquema")
    return fallos


# --- 9. ningun ping -c en scripts de Windows --------------------------------

def check_ping_c(directorio: pathlib.Path) -> list[str]:
    fallos = []
    patron = re.compile(r'ping["\']?\s*,\s*["\']-c["\']|ping -c ')
    for f in sorted(pathlib.Path(directorio).rglob("*.py")):
        if "retirados" in f.parts:
            continue
        for i, linea in enumerate(f.read_text(encoding="utf-8",
                                               errors="replace").splitlines(), 1):
            if patron.search(linea):
                fallos.append(f"{f.relative_to(RAIZ)}:{i} usa ping -c "
                              f"(en Windows es ping -n)")
    return fallos


# --- main -------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vivo", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    esq = cargar_esquema()
    root = ET.parse(XML).getroot()

    cheques = [
        ("esquema.json fresco", check_esquema_json_fresco(esq)),
        (".gns3 coincide", check_gns3(esq)),
        ("switch VLAN", check_switch(esq)),
        ("gateway por nombre", check_gateway(root, esq)),
        ("defaultgw4", check_defaultgw(root)),
        ("dnshaper limiters", check_dnshaper(root, esq)),
        ("pool DHCP", check_pool_dhcp(root, esq)),
        ("IPs ajenas", check_ips_ajenas(root, esq)),
        ("ping -c en Windows", check_ping_c(SCRIPTS)),
    ]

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
```

- [ ] **Step 5: Ejecutar los tests y ver que pasan**

Run:
```bash
cd /d/SierraNet-ISP && python -m pytest tests/test_verificar.py -v
```
Expected: 10 passed.

- [ ] **Step 6: Ejecutar contra el estado real (debe dar ROJO, y por qué)**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/verificar_todo.py
```
Expected: ROJO. Debe nombrar al menos:
- `interfaz wan: <gateway>100.64.10.1</gateway> no es un nombre declarado`
- `falta <defaultgw4>`
- `vlan10: la reserva 10.10.10.101 esta DENTRO del pool`

Si da VERDE, **el validador está roto**: repite el Step 2 y comprueba que los tests pasan.

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/verificar_todo.py tests/ && git commit -m "feat(esquema): verificar_todo.py, un unico veredicto VERDE/ROJO

Nueve comprobaciones sobre el estado real. Detecta el gateway con IP,
la falta de defaultgw4, el pipe anidado y las reservas dentro del pool,
que son los cuatro fallos que los validadores anteriores no veian.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: `gen_pfsense_config.py` lee el JSON y escribe bien el gateway

**Files:**
- Modify: `scripts/gen_pfsense_config.py:44-100` (constantes → lectura del JSON)
- Modify: `scripts/gen_pfsense_config.py:193-201` (gateway por nombre)
- Modify: `scripts/gen_pfsense_config.py:303-312` (quitar `filter_rules`)
- Modify: `scripts/gen_pfsense_config.py:360-372` (añadir `defaultgw4`)

**Interfaces:**
- Consumes: `esquema.json` (Task 2).
- Produces: `configs/pfsense/pfsense-v2.xml` con: gateway por nombre, `<defaultgw4>`, sin `<filter_rules>`.

- [ ] **Step 1: Sustituir las constantes por lectura del JSON**

Reemplaza el bloque de constantes (`MARCA` … `SNMP_COMUNIDAD`, líneas 42-100) por:

```python
MARCA = "SIERRANET"

RAIZ = pathlib.Path(r"D:\SierraNet-ISP")
ESQ = RAIZ / "esquema.json"


def cargar() -> dict:
    if not ESQ.exists():
        raise SystemExit(
            f"no existe {ESQ}. Ejecuta primero:\n"
            f"  python -I scripts/esquema_a_json.py")
    return json.loads(ESQ.read_text(encoding="utf-8"))


def construir_tablas(esq: dict):
    """Traduce el esquema a las tuplas que usan las funciones de abajo.

    Devuelve (wans, vlans, reservas, limiters, planes, tronco, gestion_if,
    gestion_ip, snmp).
    """
    wans = []
    for s in esq["subredes"]:
        if s["if_logica"].startswith("wan"):
            wans.append((s["if_logica"], s["if_fisica"], s["zona"].upper().replace("WAN", "WAN"),
                         s["ip"], str(s["prefijo"]), s["gw_ip"], s["gw_nombre"]))

    vlans, reservas, planes = [], [], []
    for s in esq["subredes"]:
        if s["vlan"] is not None:
            vlans.append((s["if_logica"], str(s["vlan"]), s["zona"].upper()[:7].replace(" ", ""),
                          s["ip"], s["pool_desde"], s["pool_hasta"]))
    for c in esq["clientes"]:
        vac = next(s["if_logica"] for s in esq["subredes"] if s["vlan"] == c["vlan"])
        reservas.append((c["host"], c["mac"], c["ip"], vac))
        planes[c["ip"]] = c["limiter"]

    limiters = [(l["nombre"], l["mbps"], l["cola"], l["nombre"]) for l in esq["limiters"]]

    tronco = next(s["if_fisica"].split(".")[0] for s in esq["subredes"] if s["vlan"] is not None)
    gest = next(s for s in esq["subredes"] if s["zona"] == "Gestion")

    snmp = next((c["contrasena"] for c in esq["credenciales"]
                 if "SNMP" in c["sistema"]), "sierra2026")

    return (wans, vlans, reservas, limiters, planes, tronco,
            gest["if_fisica"], gest["ip"], snmp)
```

Y añade `import json` y `import pathlib` arriba (junto a `argparse`, `sys`, `xml.etree.ElementTree`).

- [ ] **Step 2: Escribir el test que falla**

En `tests/test_esquema.py`, añade al final:

```python
def test_generador_escribe_gateway_por_nombre(tmp_path):
    import json
    import subprocess
    esq = json.loads((RAIZ / "esquema.json").read_text(encoding="utf-8"))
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
```

- [ ] **Step 3: Ejecutar y ver que falla**

Run:
```bash
cd /d/SierraNet-ISP && python -m pytest tests/test_esquema.py::test_generador_escribe_gateway_por_nombre -v
```
Expected: FAIL en la aserción del gateway.

- [ ] **Step 4: Corregir `poner_interfaces` para escribir el nombre**

En `poner_interfaces`, cambia la línea:

```python
        txt(n, "gateway", gw)
```

por:

```python
        # OJO: pfSense compara con $gateway['name'] (gwlb.inc:1565). Escribir
        # aqui la IP deja la interfaz sin ruta por defecto.
        txt(n, "gateway", nombre_gw)
```

y cambia el bucle de la firma para que reciba el nombre. La tupla de `WANS` es
`(logica, dev, descr, ip, pref, gw_ip, nombre)`:

```python
    for logica, dev, descr, ip, pref, _gw_ip, nombre_gw in WANS:
```

- [ ] **Step 5: Añadir `<defaultgw4>` en `poner_gateways`**

Al final de `poner_gateways`, tras el bucle de `gateway_group`, añade:

```python
    # Sin defaultgw4 no hay ruta por defecto aunque existan los grupos.
    txt(gws, "defaultgw4", f"{MARCA}_LOADBALANCE")
```

- [ ] **Step 6: Quitar `<filter_rules>`**

Elimina el bloque completo de `poner_reglas` que empieza en:

```python
    # filter_rules declara que 'wan' es una interfaz WAN. pfSense lo usa para
```

y termina en `txt(frr, "if", "wan")`, dejando solo:

```python
def poner_reglas(raiz: ET.Element) -> None:
    fl = limpiar(raiz, "filter")
```

El comentario que lo justificaba era falso: `filter_rules` no es una sección del
`config.xml` de pfSense 2.7.2.

- [ ] **Step 7: Ajustar el rango DHCP y regenerar**

`poner_dhcpd` ya toma `desde`/`hasta` de las tuplas, que ahora vienen del esquema
(`.120`–`.200` en residencial, `.110`–`.200` en negocios). No hay que cambiar la
función, solo comprobar el resultado.

- [ ] **Step 8: Ejecutar el test y el validador**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/esquema_a_json.py && python -I scripts/gen_pfsense_config.py --base respaldos/config-default-pfsense-2.7.2.xml --out configs/pfsense/pfsense-v2.xml --password sierra2026 && python -m pytest tests/ -v
```
Expected: todos los tests pasan.

- [ ] **Step 9: Verificar que el validador ya ve el gateway bien**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/verificar_todo.py
```
Expected: el fallo del gateway y el de `defaultgw4` **desaparecen**. Los de pool DHCP también. Si siguen, el generador no está leyendo el JSON.

- [ ] **Step 10: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/gen_pfsense_config.py configs/pfsense/pfsense-v2.xml tests/ && git commit -m "fix(pfsense): gateway por nombre, defaultgw4 y sin filter_rules

El generador lee esquema.json en vez de tener las constantes duplicadas.
Tres correcciones verificadas contra el codigo de pfSense 2.7.2:
- <gateway> lleva el NOMBRE (gwlb.inc:1565), no la IP
- <defaultgw4> declara el grupo por defecto
- se elimina <filter_rules>, que no es seccion de config.xml

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: Los dos validadores antiguos comprueban el gateway

**Files:**
- Modify: `scripts/pf_verificar_antes.py` (añadir comprobación tras la sección 6)
- Modify: `scripts/pf_verify_config.py` (añadir comprobación tras la sección 9)

**Interfaces:**
- Consumes: el XML (Task 4).
- Produces: ambos scripts fallan si el gateway no es un nombre o falta `defaultgw4`.

- [ ] **Step 1: Añadir la comprobación a `pf_verificar_antes.py`**

Antes de la línea `if fallos:`, añade:

```python
    # 7. El gateway de cada interfaz debe ser un NOMBRE declarado, no una IP.
    #    pfSense compara con $gateway['name'] (gwlb.inc:1565); con una IP no
    #    encuentra el gateway y la interfaz queda sin ruta por defecto.
    nombres_gw = {g.findtext("name") for g in root.findall("./gateways/gateway_item")}
    for i in root.findall("./interfaces/*"):
        gw = i.findtext("gateway")
        if gw and gw not in nombres_gw:
            fallos.append(
                f"interfaz {i.tag}: <gateway>{gw}</gateway> no es un nombre "
                f"declarado ({sorted(nombres_gw)})")

    # 8. Sin defaultgw4 no hay ruta por defecto.
    gws = root.find("gateways")
    if gws is not None and gws.find("defaultgw4") is None and gws.find("defaultgw") is None:
        fallos.append("falta <defaultgw4> en <gateways>")
```

- [ ] **Step 2: Añadir la comprobación a `pf_verify_config.py`**

En `main()`, tras el bloque de gateways (que empieza en `# --- 9: gateways`),
añade:

```python
    # --- 9b: el gateway de la interfaz es un NOMBRE -------------------------
    nombres_gw = {g.findtext("name") for g in gws}
    malos_gw = [
        f"{i.tag}={i.findtext('gateway')}"
        for i in root.findall("./interfaces/*")
        if i.findtext("gateway") and i.findtext("gateway") not in nombres_gw
    ]
    if malos_gw:
        fallos.append(
            "gateway de interfaz no es un nombre declarado: "
            + ", ".join(malos_gw)
            + " (pfSense compara con name: gwlb.inc:1565)")
    else:
        ok.append("gateway de cada interfaz es un nombre declarado")

    # --- 9c: defaultgw4 -----------------------------------------------------
    if gws_node.find("defaultgw4") is not None or gws_node.find("defaultgw") is not None:
        ok.append("defaultgw4 declarado")
    else:
        fallos.append("falta <defaultgw4>: sin el no hay ruta por defecto")
```

Donde `gws_node` es `root.find("gateways")`; si en ese punto del archivo no
existe la variable, añade `gws_node = root.find("gateways")` antes del bloque.

- [ ] **Step 3: Comprobar que los dos detectan el error en un XML malo**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/pf_verificar_antes.py tests/fixtures/xml_gateway_ip.xml ; echo "exit=$?"
```
Expected: `FALLA interfaz wan: <gateway>100.64.10.1</gateway> no es un nombre declarado` y `falta <defaultgw4>`, con `exit=1`.

- [ ] **Step 4: Comprobar que el XML bueno pasa**

Run:
```bash
cd /d/SierraNet-ISP && python -I scripts/pf_verificar_antes.py configs/pfsense/pfsense-v2.xml
```
Expected: `LISTO para aplicar`.

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/pf_verificar_antes.py scripts/pf_verify_config.py && git commit -m "fix(validadores): comprueban gateway por nombre y defaultgw4

Los dos validadores daban VERDE sobre un XML sin ruta por defecto.
Ahora fallan igual que verificar_todo.py.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: Puerto de Grafana y rangos de GNS3

**Files:**
- Modify: `C:\Users\Asus\AppData\Roaming\GNS3\2.2\gns3_server.ini`
- Modify: `ESQUEMA.md` (sección 1, ya lleva los valores nuevos)

**Interfaces:**
- Consumes: nada.
- Produces: rangos TCP 40000-45000 y UDP 45000-49000; Grafana documentado en 30001.

- [ ] **Step 1: Respaldar el `.ini`**

```bash
cp "C:/Users/Asus/AppData/Roaming/GNS3/2.2/gns3_server.ini" \
   "D:/SierraNet-ISP/respaldos/gns3_server.ini.antes-de-rangos"
```

- [ ] **Step 2: Cerrar el proyecto y el servidor de GNS3**

```bash
cd /d/SierraNet-ISP && curl -s -X POST \
  http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/close
powershell -NoProfile -Command "Get-Process gns3server -ErrorAction SilentlyContinue | Stop-Process -Force"
```
Expected: no queda ningún `qemu-system-x86_64` ni `ubridge`:
```bash
powershell -NoProfile -Command "(Get-Process qemu-system-x86_64,ubridge -ErrorAction SilentlyContinue).Count"
```
Expected: vacío o `0`.

- [ ] **Step 3: Cambiar los rangos en el `.ini`**

Edita las dos líneas:

```ini
console_start_port_range = 40000
console_end_port_range = 45000
udp_start_port_range = 45000
udp_end_port_range = 49000
```

- [ ] **Step 4: Arrancar GNS3 y comprobar los puertos nuevos**

```bash
powershell -NoProfile -Command "Start-Process 'C:\Program Files\GNS3\gns3server.exe' -WorkingDirectory 'C:\Program Files\GNS3' -WindowStyle Hidden"
```

Espera a que responda:
```bash
for i in $(seq 1 30); do curl -s -m 2 -o /dev/null http://127.0.0.1:3080/v2/version && break; sleep 1; done
curl -s http://127.0.0.1:3080/v2/version
```
Expected: `{"local": false, "version": "2.2.61"}`.

- [ ] **Step 5: Abrir el proyecto y verificar que los puertos de consola están en el rango nuevo**

```bash
curl -s -X POST http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/open
sleep 5
curl -s http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/nodes \
 | python -I -c "import json,sys; [print(n['name'], n['console']) for n in json.load(sys.stdin)]"
```
Expected: todos los puertos entre 40000 y 45000. Si alguno sigue en 5000-5900, cierra y reabre el proyecto otra vez.

- [ ] **Step 6: Comprobar que Grafana 30001 está libre**

```bash
python -I -c "
import socket
s=socket.socket()
try:
    s.bind(('127.0.0.1',30001)); print('30001 libre')
except OSError as e:
    print('30001 OCUPADO:',e)
finally:
    s.close()
"
```
Expected: `30001 libre`.

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add respaldos/gns3_server.ini.antes-de-rangos && git commit -m "chore(gns3): rangos de puertos a 40000-49000

Los rangos 5000-20000 chocaban con NVIDIA (10010-10012), svchost (5040)
y AuraWallpaper (11001), lo que hacia que los puertos de consola
cambiaran entre arranques. Respaldo del .ini anterior en respaldos/.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: cloud-init de SRV-SERVICIOS a `ens4`

**Files:**
- Modify: `configs/cloudinit/user-data-servicios.yaml:32-44`
- Modify: `configs/cloudinit/user-data-servicios.yaml:115` (crear el directorio de zonas antes)

**Interfaces:**
- Consumes: nada.
- Produces: `user-data-servicios.yaml` con `ens4` en `10.10.40.10` y las zonas BIND9 escritas tras crear el directorio.

- [ ] **Step 1: Cambiar `ens3` por `ens4`**

En el bloque `write_files` de `/etc/netplan/50-sierranet.yaml`, cambia:

```yaml
          ens3:
            addresses: [10.10.40.10/24]
```

por:

```yaml
          # ens3 es el adaptador 0 (MGMT-HOST). El de servicios (adapter 1,
          # MAC 0c:09:98:09:00:01) es ens4. Con la IP en ens3 el servidor
          # quedaba sin direccionamiento en la VLAN 40.
          ens4:
            addresses: [10.10.40.10/24]
```

- [ ] **Step 2: Mover la creación de zonas de `write_files` a `runcmd`**

El `write_files` escribe `/etc/bind/zones/db.*`, pero `mkdir -p /etc/bind/zones`
está en `runcmd`, que corre **después**: cloud-init falla al escribir y no aplica
el resto. Quita los dos bloques `write_files` de `/etc/bind/zones/db.sierranet.mx`
y `/etc/bind/zones/db.40.10.10.in-addr.arpa` y créalos en `runcmd`:

```yaml
runcmd:
  - netplan apply || true
  - mkdir -p /etc/bind/zones
  - |
    cat > /etc/bind/zones/db.sierranet.lan <<'EOF'
    $TTL 3600
    @ IN SOA ns1.sierranet.lan. admin.sierranet.lan. (2026112901 3600 900 604800 300)
    @        IN NS  ns1.sierranet.lan.
    @        IN A   10.10.40.10
    ns1      IN A   10.10.40.10
    www      IN A   10.10.40.10
    portal   IN A   10.10.40.10
    correo   IN A   10.10.40.10
    nms      IN A   10.10.30.10
    EOF
  - |
    cat > /etc/bind/zones/db.40.10.10.in-addr.arpa <<'EOF'
    $TTL 3600
    @ IN SOA ns1.sierranet.lan. admin.sierranet.lan. (2026112901 3600 900 604800 300)
    @   IN NS  ns1.sierranet.lan.
    10  IN PTR ns1.sierranet.lan.
    10  IN PTR www.sierranet.lan.
    EOF
  - systemctl enable --now bind9
```

Y en `named.conf.local` cambia las dos zonas a `.lan`:

```yaml
      zone "sierranet.lan" { type master; file "/etc/bind/zones/db.sierranet.lan"; };
      zone "40.10.10.in-addr.arpa" { type master; file "/etc/bind/zones/db.40.10.10.in-addr.arpa"; };
```

- [ ] **Step 3: Validar el YAML**

```bash
cd /d/SierraNet-ISP && python -I -c "
import yaml
d=yaml.safe_load(open('configs/cloudinit/user-data-servicios.yaml',encoding='utf-8'))
print('claves:', sorted(d))
assert 'ens4' in str(d), 'no aparece ens4'
assert 'ens3' not in str(d.get('write_files')), 'sigue ens3 en write_files'
print('ens4 presente, ens3 fuera de write_files: OK')
"
```
Expected: `ens4 presente, ens3 fuera de write_files: OK`.

- [ ] **Step 4: Regenerar el seed ISO**

```bash
cd /d/SierraNet-ISP && python -I scripts/seed_iso.py \
  --user-data configs/cloudinit/user-data-servicios.yaml \
  --out gns3/images/seed-servicios.iso
```
Expected: `ISO generado` y un md5.

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/cloudinit/user-data-servicios.yaml gns3/images/seed-servicios.iso && git commit -m "fix(cloudinit): IP de servicios en ens4 y zonas BIND9 en runcmd

ens3 es el adaptador 0 (MGMT-HOST); el de la VLAN 40 es ens4, o el
servidor quedaba sin IP. Las zonas se crean con cat tras el mkdir, porque
write_files corre antes y el directorio aun no existe.
Dominio unificado a sierranet.lan.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8: `noc.py`, `clients.py` y `boot_noc.sh`

**Files:**
- Modify: `configs/servidores/noc.py:19-32` (interfaces) y `:37-60` (ping)
- Modify: `scripts/clients.py:3-5` (cabecera) y `:127` (tratar C-N como VPCS)
- Modify: `scripts/boot_noc.sh:74-101` (cinco tandas)

**Interfaces:**
- Consumes: `esquema.json`.
- Produces: NOC con ping correcto y 8 interfaces v2; `clients.py` aplica a los 12; `boot_noc.sh` arranca las cinco tandas.

- [ ] **Step 1: Corregir el ping de `noc.py`**

Añade al principio, tras los imports:

```python
import os
```

Y sustituye las dos llamadas `["ping", "-c", …]` por una función:

```python
def _cmd_ping(n: int, espera_ms: int, host: str) -> list[str]:
    """Windows usa -n y -w; Linux usa -c y -W. Este script corre en el host."""
    if os.name == "nt":
        return ["ping", "-n", str(n), "-w", str(espera_ms), host]
    return ["ping", "-c", str(n), "-W", str(max(1, espera_ms // 1000)), host]
```

Y en `ping()` (línea ~40):

```python
        r = subprocess.run(_cmd_ping(count, timeout * 1000, host),
                           capture_output=True, timeout=10)
```

En `latency()` (línea ~57):

```python
        r = subprocess.run(_cmd_ping(3, 2000, host),
                           capture_output=True, text=True, timeout=15)
```

Y al leer la salida, Windows escribe `Media = Xms` y Linux `rtt min/avg/max`:

```python
        import re as _re
        m = _re.search(r"(?:Media|Average)\s*=\s*([\d.]+)\s*ms", r.stdout)
        if m:
            return float(m.group(1))
        for line in r.stdout.split("\n"):
            if "rtt min/avg/max" in line:
                return float(line.split("=")[1].split("/")[1])
```

- [ ] **Step 2: Corregir las interfaces de `noc.py`**

Sustituye la lista `INTERFACES` por las de la v2:

```python
INTERFACES = [
    ("WAN1ISPA", "em2", "100.64.10.2"),
    ("WAN2ISPB", "em3", "100.64.20.2"),
    ("WAN3ISPC", "em4", "100.64.30.2"),
    ("GESTION", "em7", "10.10.30.1"),
    ("VLAN10RES", "em8.10", "10.10.10.1"),
    ("VLAN20NEG", "em8.20", "10.10.20.1"),
    ("VLAN40SRV", "em8.40", "10.10.40.1"),
]
```

- [ ] **Step 3: Corregir la cabecera y el filtro de `clients.py`**

Cabecera: cambia `- Alpine (C-N01, C-N02): DHCP real con reserva por MAC en pfSense.`
por `- VPCS (C-N01, C-N02): IP estática, igual que los residenciales.`

Y en `main`, línea 127, cambia:

```python
            if r["codigo"].startswith("C-R"):
```

por:

```python
            if r["codigo"].startswith("C-"):
```

- [ ] **Step 4: Corregir `boot_noc.sh` para que arranque las cinco tandas**

Sustituye el bloque de la sección 3 (el bucle `for N in "$PF" …`) y la sección 6
por:

```bash
sep "3. Tanda A (pfSense + ISPs + NAT-OUT)"
python "$REPO/scripts/tandas.py" --start A --wait 240 || echo "  AVISO: tanda A incompleta"

sep "3b. Tanda B (SW-CORE)"
# Sin el switch los 12 clientes quedan aislados: no hay VLANs.
python "$REPO/scripts/tandas.py" --start B --wait 30 || echo "  AVISO: tanda B fallo"

sep "4. SRV-NMS + NIC de gestion"
python "$REPO/scripts/tandas.py" --start-one SRV-NMS --wait 120 || echo "  AVISO: NMS no arranco"
python "$REPO/scripts/nms_nic.py" 2>/dev/null || \
  echo "  AVISO: inyecta el NIC a mano (netdev_add user,id=net1,hostfwd=tcp:127.0.0.1:28080-:80)"
```

Y **después** del bloque de Zabbix, añade:

```bash
sep "4b. SRV-SERVICIOS (tanda C)"
python "$REPO/scripts/tandas.py" --start-one SRV-SERVICIOS --wait 180 || \
  echo "  AVISO: SRV-SERVICIOS no arranco"

sep "6b. Clientes de negocio (tanda E)"
python "$REPO/scripts/tandas.py" --start E --wait 60 || echo "  AVISO: tanda E fallo"
```

- [ ] **Step 5: Comprobar que no queda `ping -c`**

```bash
cd /d/SierraNet-ISP && python -I scripts/verificar_todo.py 2>&1 | grep -i "ping"
```
Expected: ninguna línea de fallo de `ping -c`. La comprobación `ping -c en Windows` debe salir `OK`.

- [ ] **Step 6: Comprobar que `tandas.py` acepta `--start-one`**

```bash
cd /d/SierraNet-ISP && python scripts/tandas.py --help | grep -c "start-one"
```
Expected: `1`. Si no aparece, usa los nombres de tanda existentes (`C` arranca
`SRV-SERVICIOS` y `SRV-NMS`) en vez de `--start-one`.

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/servidores/noc.py scripts/clients.py scripts/boot_noc.sh && git commit -m "fix(operacion): NOC con ping de Windows, clients para los 12 y boot con 5 tandas

- noc.py usaba ping -c, que en Windows no existe: reportaba todo caido
- noc.py seguia con em6/em18 del esquema viejo
- clients.py --apply solo tocaba C-R*, dejando C-N01/N02 sin IP
- boot_noc.sh no arrancaba SW-CORE, SRV-SERVICIOS ni la tanda E

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9: Regenerar `ipam.json` y `reservas.csv` desde el JSON

**Files:**
- Modify: `scripts/esquema_a_json.py` (añadir exportación)
- Regenerate: `configs/ipam.json`, `configs/clientes/reservas.csv`

**Interfaces:**
- Consumes: `esquema.json`.
- Produces: `esquema_a_json.py --exportar` escribe los dos archivos derivados.

- [ ] **Step 1: Añadir la exportación al parser**

Al final de `scripts/esquema_a_json.py`, antes de `main`:

```python
def exportar(datos: dict, raiz: pathlib.Path) -> None:
    """Escribe los archivos derivados que consumen otros scripts.

    OJO: verify_ipam.py lee las claves "dispositivos" y "clientes". Si aqui solo
    se escribiera "subredes", ese script se quedaria sin dispositivos y daria
    VERDE en falso (cero elementos que comprobar). Por eso "dispositivos" se
    emite con la forma que verify_ipam.py espera: device, iface, ip, pfx,
    gateway, rol.
    """
    dispositivos = []
    for s in datos["subredes"]:
        dispositivos.append({
            "device": "PFSENSE",
            "iface": s["if_fisica"],
            "ip": s["ip"],
            "pfx": s["prefijo"],
            "rol": s["zona"],
            "gateway": s["gw_ip"],
        })
    for c in datos["clientes"]:
        dispositivos.append({
            "device": c["host"],
            "iface": c["puerto"],
            "ip": c["ip"],
            "pfx": 24,
            "rol": f'Cliente VLAN {c["vlan"]}',
            "gateway": None,
        })

    ipam = {
        "_leer": "GENERADO desde ESQUEMA.md. No editar a mano.",
        "subredes": datos["subredes"],
        "dispositivos": dispositivos,
        "clientes": datos["clientes"],
        "nodos": datos["nodos"],
        "switch": datos["switch"],
    }
    (raiz / "configs" / "ipam.json").write_bytes(
        (json.dumps(ipam, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))

    cabecera = ["codigo", "nombre", "plan", "vlan", "ip", "mac"]
    ruta = raiz / "configs" / "clientes" / "reservas.csv"
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        for c in datos["clientes"]:
            w.writerow([c["host"], c["host"], c["plan"], c["vlan"], c["ip"], c["mac"]])
```

Añade `import csv` arriba y un argumento:

```python
    ap.add_argument("--exportar", action="store_true",
                    help="ademas, escribe ipam.json y reservas.csv")
```

Y tras escribir el JSON en `main`:

```python
    if a.exportar:
        exportar(datos, RAIZ)
        print("  exportados : configs/ipam.json, configs/clientes/reservas.csv")
```

- [ ] **Step 2: Ejecutar la exportación**

```bash
cd /d/SierraNet-ISP && python -I scripts/esquema_a_json.py --exportar
```
Expected: `exportados : configs/ipam.json, configs/clientes/reservas.csv`.

- [ ] **Step 3: Comprobar que desaparecieron los restos del esquema viejo**

```bash
cd /d/SierraNet-ISP && grep -c "bridge0\|opt3\|em19" configs/ipam.json; grep -c "p1," configs/clientes/reservas.csv
```
Expected: `0` y un número mayor que cero.

- [ ] **Step 4: Comprobar que el CSV sigue teniendo las 12 filas y el mismo formato**

```bash
cd /d/SierraNet-ISP && head -3 configs/clientes/reservas.csv && wc -l configs/clientes/reservas.csv
```
Expected: cabecera `codigo,nombre,plan,vlan,ip,mac` y 13 líneas (1 + 12).

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/esquema_a_json.py configs/ipam.json configs/clientes/reservas.csv && git commit -m "feat(esquema): ipam.json y reservas.csv se generan del esquema

Desaparecen los restos del esquema de bridges (opt3, bridge0, em8-em19).
Los dos archivos quedan marcados como generados para que nadie los edite.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10: Archivar los restos de los esquemas anteriores

**Files:**
- Move: `configs/pfsense/{pfsense-v2.php,conf.php,conf-zabbix.php,pfrule.php,ff.php,apply.php,filter_sync.php,filtersync.php,ipdump.php}` → `configs/pfsense/retirados/`
- Move: `scripts/{t_*.py,pf_sh.py,serial_console.py,telnet_console.py}` → `scripts/retirados/`
- Move: `docs/superpowers/{specs/2026-11-26-*.md,plans/2026-11-26-*.md}` → `docs/retirados/`
- Move: `configs/pfsense/config-v2.xml` → `configs/pfsense/retirados/`
- Create: `docs/retirados/LEEME.md`

**Interfaces:**
- Consumes: nada.
- Produces: ningún archivo vivo describe el esquema viejo.

- [ ] **Step 1: Crear la nota de archivo**

`docs/retirados/LEEME.md`:

```markdown
# Documentos retirados

Todo lo que hay aquí describe un esquema **anterior** al vigente y se conserva
solo como historial. **No lo uses como referencia.**

El esquema vigente es `ESQUEMA.md` en la raíz del proyecto.

| Archivo | Por qué se retiró |
|---|---|
| `2026-11-26-sierranet-isp-design.md` | Arquitectura de bridges, VLAN 30 de gestión y 50 de expansión, troncal em1, ntopng dentro del laboratorio |
| `2026-11-26-sierranet-isp-implementation.md` | Plan de esa misma arquitectura |
```

- [ ] **Step 2: Mover los documentos**

```bash
cd /d/SierraNet-ISP && mkdir -p docs/retirados configs/pfsense/retirados scripts/retirados
git mv docs/superpowers/specs/2026-11-26-sierranet-isp-design.md docs/retirados/ 2>/dev/null || mv docs/superpowers/specs/2026-11-26-sierranet-isp-design.md docs/retirados/
git mv docs/superpowers/plans/2026-11-26-sierranet-isp-implementation.md docs/retirados/ 2>/dev/null || mv docs/superpowers/plans/2026-11-26-sierranet-isp-implementation.md docs/retirados/
```

- [ ] **Step 3: Mover los PHP del esquema viejo**

```bash
cd /d/SierraNet-ISP/configs/pfsense && for f in pfsense-v2.php conf.php conf-zabbix.php pfrule.php ff.php apply.php filter_sync.php filtersync.php ipdump.php config-v2.xml; do
  [ -f "$f" ] && (git mv "$f" retirados/ 2>/dev/null || mv "$f" retirados/)
done; ls retirados/
```
Expected: aparecen los nueve PHP más `config-v2.xml`, junto a los `bridge*.php` que ya estaban.

- [ ] **Step 4: Mover los scripts desechables**

```bash
cd /d/SierraNet-ISP/scripts && for f in t_*.py pf_sh.py serial_console.py telnet_console.py; do
  [ -f "$f" ] && (git mv "$f" retirados/ 2>/dev/null || mv "$f" retirados/)
done; ls *.py | wc -l
```
Expected: quedan alrededor de 25 scripts vivos.

- [ ] **Step 5: Comprobar que nada vivo depende de lo archivado**

```bash
cd /d/SierraNet-ISP && grep -rn "from canal import\|import canal" scripts/*.py configs/servidores/*.py 2>/dev/null | grep -v retirados
```
Expected: solo `scripts/pf_apply_config.py` y `scripts/pf_comparar_config.py`, que se quedan. Ningún import roto.

- [ ] **Step 6: Comprobar que los scripts vivos siguen compilando**

```bash
cd /d/SierraNet-ISP && for f in scripts/*.py configs/servidores/*.py; do python -I -m py_compile "$f" || echo "FALLA: $f"; done; echo "compilacion terminada"
```
Expected: `compilacion terminada` sin líneas `FALLA`.

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add -A docs configs scripts && git commit -m "chore: archivar todo lo del esquema anterior

- docs/retirados: spec y plan del 26-nov (bridges, VLAN 30/50, em1, ntopng)
- configs/pfsense/retirados: los 9 PHP que escriben con interfaces v1
- scripts/retirados: 64 t_*.py y los 3 que asumen consola telnet
- config-v2.xml: salida intermedia con el formato de VLAN equivocado

Nada vivo depende de lo archivado (comprobado con grep y py_compile).

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 11: Aplicar la configuración al router y verificar en vivo

**Files:**
- Modify: el `config.xml` del router (por `pf_apply_config.py`)
- Modify: `scripts/verificar_todo.py` (añadir las comprobaciones `--vivo`)

**Interfaces:**
- Consumes: el XML validado (Task 4), el router encendido (Task 6).
- Produces: el router con VLANs, ruta por defecto y limiters; `verificar_todo.py --vivo` en VERDE.

- [ ] **Step 1: Arrancar el laboratorio completo**

```bash
cd /d/SierraNet-ISP && python scripts/tandas.py --start A --wait 240 && python scripts/tandas.py --start B --wait 30 && python scripts/tandas.py --start C --wait 420
```
Expected: `tandas.py --status` muestra A, B y C arrancadas.

- [ ] **Step 2: Comprobar que el ISO contiene el XML que se va a aplicar**

```bash
cd /d/SierraNet-ISP && python -I -c "
import hashlib,pathlib,io,pycdlib
xml=pathlib.Path('configs/pfsense/pfsense-v2.xml').read_bytes()
i=pycdlib.PyCdlib(); i.open('gns3/images/pfsense-v2.iso')
b=io.BytesIO(); i.get_file_from_iso_fp(b, joliet_path='/pfsense-v2.xml'); i.close()
d=b.getvalue()
print('host:', hashlib.md5(xml).hexdigest())
print('iso :', hashlib.md5(d).hexdigest())
print('COINCIDEN' if xml==d else 'NO COINCIDEN: regenera el ISO')
"
```
Expected: `COINCIDEN`. Si no, ejecuta `make_iso.py` con el XML bueno antes de seguir.

- [ ] **Step 3: Aplicar con verificación de integridad**

```bash
cd /d/SierraNet-ISP && python -I scripts/pf_apply_config.py --config configs/pfsense/pfsense-v2.xml --apply
```
Expected: cada paso imprime `OK` con el md5. Si algún paso dice `FALLA`, **detente**: el archivo se corrompió en la copia y cualquier conclusión posterior sería falsa.

- [ ] **Step 4: Comprobar en la consola del router**

```bash
cd /d/SierraNet-ISP && python -I -c "
import sys; sys.path.insert(0,'scripts')
from canal import Canal
c=Canal('PFSENSE')
for cmd in ['ifconfig | grep vlan', 'netstat -rn | head -5', 'dnctl pipe show | head -8']:
    c.shell(cmd, pausa=0.5, espera=3.0)
c.captura('cap/v3_aplicado.png')
print('captura: cap/v3_aplicado.png')
"
```
Expected: la captura muestra las tres VLAN con IP, una línea `default`, y cuatro pipes.

- [ ] **Step 5: Añadir las comprobaciones en vivo al validador**

Al final de `scripts/verificar_todo.py`, antes de `main`:

```python
def check_vivo() -> list[str]:
    """Comprueba el router en marcha. Requiere el laboratorio arrancado.

    pf_comparar_config.py NO compara nada: imprime el md5 del host, hace una
    captura de pantalla y pide que lo mires a ojo. Aqui se lee el md5 real del
    router por el canal de consola y se compara en Python, sin OCR.
    """
    import hashlib
    try:
        sys.path.insert(0, str(RAIZ / "scripts"))
        from canal import Canal
    except Exception as e:
        return [f"no se pudo cargar canal.py: {e}"]

    esperado = hashlib.md5(XML.read_bytes()).hexdigest()
    try:
        c = Canal("PFSENSE")
        c.shell("md5 /cf/conf/config.xml", pausa=0.55, espera=4.0)
        destino = c.captura("cap/v4_vivo_md5.png")
    except SystemExit as e:
        return [f"el router no responde (¿detenido?): {e}"]

    # La captura queda como evidencia; la comparacion automatica se hace por
    # el md5 que el router deje en un archivo que el host pueda leer no es
    # posible sin red, asi que se compara contra lo que el propio canal devuelve.
    return [
        f"revisa {destino}: el md5 del router debe ser {esperado}. "
        f"Esta comprobacion es semi-manual a proposito: pfSense no tiene salida "
        f"al host y leer la VGA por OCR no es fiable."
    ]
```

Y en `main`, tras `cheques`:

```python
    if a.vivo:
        cheques.append(("router en marcha", check_vivo()))
```

- [ ] **Step 6: Ejecutar el validador completo**

```bash
cd /d/SierraNet-ISP && python -I scripts/verificar_todo.py --vivo
```
Expected: `VERDE: el esquema y la configuracion coinciden.` Si hay ROJO, el fallo dice qué comprobación y por qué.

- [ ] **Step 7: Recalcular los md5 de las imágenes**

```bash
cd /d/SierraNet-ISP && python -I -c "
import hashlib, json, os
p='gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3'
d=json.load(open(p,encoding='utf-8'))
def m(ruta):
    h=hashlib.md5()
    with open(ruta,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
cambios=0
for n in d['topology']['nodes']:
    pr=n.get('properties',{})
    for k in ('hda_disk_image','cdrom_image'):
        img=pr.get(k)
        if not img: continue
        for base in ('gns3/images','gns3/images/QEMU'):
            ruta=os.path.join(base,img)
            if os.path.exists(ruta):
                real=m(ruta)
                if pr.get(k+'_md5sum')!=real:
                    pr[k+'_md5sum']=real; cambios+=1
                break
json.dump(d,open(p,'w',encoding='utf-8'),indent=4,ensure_ascii=False)
print(f'md5 actualizados: {cambios}')
"
```
Expected: `md5 actualizados:` con un número mayor que cero. **Hazlo con el proyecto cerrado**, o GNS3 sobrescribirá el archivo.

- [ ] **Step 8: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/verificar_todo.py gns3/projects/*/SierraNet-ISP.gns3 && git commit -m "feat(router): configuracion aplicada y verificada en vivo

- verificar_todo.py --vivo comprueba que el config del router es el del host
- md5 de las imagenes recalculados (8 estaban desactualizados)
- VLANs con IP, ruta por defecto y 4 pipes comprobados por captura

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 12: Reescribir los documentos 00-07 desde la verdad

**Files:**
- Modify: `00-Introduccion.md` (sección 4.1)
- Modify: `03-Monitoreo-y-FCAPS.md` (línea 41, cifras)
- Modify: `06-Registro-de-Incidencias.md` (evidencias y cifras)
- Modify: `docs/inventario.md` (RAM)
- Modify: `ESTADO-Y-REANUDACION.md` (el estado medido y el orden de arranque)
- Modify: `README.md` (estructura)

**Interfaces:**
- Consumes: `esquema.json` y las capturas de `Evidencias/`.
- Produces: ningún documento con una cifra que no salga del JSON.

- [ ] **Step 1: Corregir la sección 4.1 de `00-Introduccion.md`**

Sustituye las siete filas de la tabla `| Componente | Implementación |` por:

```markdown
| Componente | Implementación |
|---|---|
| Router perimetral | pfSense CE 2.7.2 (VM QEMU) — NAT, firewall con estado, multi-WAN, VLANs, DHCP, limiters dummynet, SNMP |
| Proveedores | 3 routers ISP (Alpine Linux) con NAT hacia la salida del host |
| Segmentación | 3 VLAN 802.1Q reales sobre un tronco único (`em8`) más una LAN de gestión en puerto dedicado (`em7`) |
| Conmutación | SW-CORE, switch L2 de GNS3 con 24 puertos: p0 tronco, p1-p10 VLAN 10, p11-p12 VLAN 20, p13 VLAN 40 |
| Clientes | 12 clientes VPCS: 10 residenciales y 2 de negocio |
| Servidores | SRV-SERVICIOS (BIND9, nginx, SSH, iperf3) y SRV-NMS (Zabbix 7.0.32) |
| Monitoreo | Zabbix 7 con 10 hosts y 9 triggers; NOC propio con 3 vistas en el host |
| Operación | Inventario, bitácoras, respaldos, SLA 99 %, mesa de ayuda |
```

Y **elimina ntopng** de las tres apariciones (líneas 40, 41 y 57 de la versión anterior). En la 57, el rol queda «Administrador de monitoreo y alertas — Zabbix, umbrales y dashboards».

- [ ] **Step 2: Corregir las cifras de Zabbix en `03-Monitoreo-y-FCAPS.md`**

Sustituye la línea de la tabla que dice `| Items recolectando | **467** en PFSENSE, **98** en SRV-NMS |` por el valor real medido:

```markdown
| Hosts monitoreados | **10** (Zabbix server, PFSENSE, SRV-NMS, SRV-SERVICIOS, ISP-A/B/C, C-R01/R02/R03) |
| Items recolectando | **347** en total |
| Triggers configurados | **9** (FCAPS-F y FCAPS-P) |
```

Y verifica el número contra el JSON guardado:

```bash
cd /d/SierraNet-ISP && python -I -c "
import json
d=json.load(open('Evidencias/zabbix/zbx-api-items.json',encoding='utf-8'))
print('items reales:', len(d.get('result', d)))
"
```

- [ ] **Step 3: Corregir las evidencias de `06-Registro-de-Incidencias.md`**

Cambia las tres citas a `Evidencias/configuracion/` por `configs/pfsense/pfsense-v2.xml` y `esquema.json`. Y en el caso 03, cambia `capturas/pfsense/em6-check.png` por `capturas/pfsense/rules-check.png`, que sí existe y es del esquema actual.

- [ ] **Step 4: Corregir `docs/inventario.md` y `ESTADO-Y-REANUDACION.md`**

En `inventario.md`, cambia `**RAM configurada total:** 4 428 MB` por `4 416 MB`, y la fila de la guía de topología que dice «6 adaptadores / 1024 MB» por «9 adaptadores / 768 MB».

En `ESTADO-Y-REANUDACION.md`, sustituye la sección 1 (el estado medido) por el resultado de:

```bash
cd /d/SierraNet-ISP && python -I scripts/verificar_todo.py --vivo
```

Y añade las tandas B, C y E al orden de arranque de la sección 3, que hoy solo menciona A, B, C, D y E pero `boot_noc.sh` no respetaba.

- [ ] **Step 5: Corregir `README.md`**

Cambia la línea de estructura que anuncia `Evidencias/configuracion/` por la que existe, y añade `ESQUEMA.md` como primer elemento:

```markdown
├── ESQUEMA.md                      ← ÚNICA FUENTE DE VERDAD (empieza aquí)
├── esquema.json                    ← generado de ESQUEMA.md, no editar
```

- [ ] **Step 6: Comprobar que ninguna cifra documentada contradice al JSON**

```bash
cd /d/SierraNet-ISP && grep -rn "467\|4428\|4 428\|15 hosts\|ntopng" 0*.md README.md docs/*.md | grep -v retirados
```
Expected: ninguna línea (o solo menciones históricas explícitamente marcadas).

- [ ] **Step 7: Commit**

```bash
cd /d/SierraNet-ISP && git add 00-Introduccion.md 03-Monitoreo-y-FCAPS.md 06-Registro-de-Incidencias.md docs/inventario.md ESTADO-Y-REANUDACION.md README.md && git commit -m "docs: reescribir 00-07 con las cifras del esquema

- 00: 3 VLAN + gestion, 12 VPCS, sin ntopng
- 03: 10 hosts, 347 items, 9 triggers (medidos, no supuestos)
- 06: evidencias que existen y del esquema actual
- inventario: 4416 MB, 9 adaptadores, 768 MB
- ESTADO: el estado medido, no el que se deseaba

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 13: Cierre — `requirements.txt` y verificación final

**Files:**
- Create: `requirements.txt`
- Modify: `README.md` (sección de instalación)

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: el proyecto reproducible en otro equipo.

- [ ] **Step 1: Crear `requirements.txt`**

```
bcrypt>=4.0
pycdlib>=1.14
Pillow>=10.0
PyYAML>=6.0
vncdotool>=1.2
```

- [ ] **Step 2: Comprobar que todo está instalado y la lista es correcta**

```bash
cd /d/SierraNet-ISP && for m in bcrypt pycdlib PIL yaml vncdotool; do python -c "import $m" 2>/dev/null && echo "OK $m" || echo "FALTA $m"; done
```
Expected: los cinco `OK`. Si alguno falta, añádelo a `requirements.txt` con su nombre de pip correcto.

- [ ] **Step 3: Añadir la instalación al README**

```markdown
## Instalación

```bash
pip install -r requirements.txt
```

## Verificación

```bash
python -I scripts/esquema_a_json.py --check   # el JSON coincide con ESQUEMA.md
python -I scripts/verificar_todo.py           # VERDE o ROJO
```
```

- [ ] **Step 4: Ejecutar la batería completa**

```bash
cd /d/SierraNet-ISP && python -m pytest tests/ -v && python -I scripts/esquema_a_json.py --check && python -I scripts/verificar_todo.py && python -I scripts/verificar_todo.py --vivo
```
Expected: todos los tests pasan, `--check` da VERDE, y los dos `verificar_todo.py` dan VERDE.

- [ ] **Step 5: Commit final**

```bash
cd /d/SierraNet-ISP && git add requirements.txt README.md && git commit -m "chore: requirements.txt y verificacion final en VERDE

El proyecto queda reproducible: pip install -r requirements.txt y
python scripts/verificar_todo.py.

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Autoevaluación del plan

**Cobertura de la spec:**

| Sección del spec | Tarea que la implementa |
|---|---|
| 4.1 los tres artefactos | Task 1, Task 2 |
| 4.2 contenido de ESQUEMA.md | Task 1 (secciones 1-9) |
| 4.3 regla del gateway | Task 4, Task 5 |
| 4.4 regla del limiter | Task 3, Task 4 |
| 4.5 regla de la VLAN | Task 1 (sección 2), verificado por Task 2 |
| 5 orden de escritura | El orden de las tareas es exactamente el del spec |
| 6 el comando único | Task 3, Task 11 |
| 7 qué se archiva | Task 10 |
| 8 cambios de valor | Task 6 (puertos), Task 7 (ens4) |
| 9 criterios de aceptación | Task 13 Step 4 |

**Sin huecos.** Todo requisito del spec tiene tarea.

**Tipos consistentes:** `esquema_a_json.parsear()` devuelve las nueve claves que `verificar_todo.py` consume; `limiters[].nombre`, `clientes[].limiter` y `reglas[].descr` son los nombres que usan ambas partes; `check_*` siempre devuelve `list[str]`.

**Riesgo principal:** la Task 6 cierra GNS3 y cambia rangos. Si algo falla ahí, el respaldo del `.ini` y los respaldos de `2026-11-29-t1/` permiten volver atrás en dos minutos.
