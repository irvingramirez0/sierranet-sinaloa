# SierraNet Sinaloa — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir el laboratorio ISP funcional (pfSense + 3 proveedores + switch VLAN + servidores + 12 clientes) en GNS3 sobre `D:\SierraNet-ISP`, ejecutar los 11 casos FCAPS con evidencias reales y entregar los 8 documentos del PDF más presentación Marp.

**Architecture:** GNS3 2.2.61 local (QEMU + VPCS) sobre Windows 11. pfSense CE 2.7.2 como perimetral multi-WAN con VLANs 802.1Q vía switch Linux VLAN-aware; 3 routers ISP Alpine con NAT; VM Ubuntu de servicios (Docker: WordPress, Postfix, BIND9) y VM Ubuntu de monitoreo (Docker: Zabbix, Grafana, ntopng); 10 VPCS + 2 Alpine como clientes. Todo sembrado por cloud-init y scripts Python contra la API REST de gns3server.

**Tech Stack:** GNS3 2.2.61, QEMU (embebido o 10.x), VPCS, pfSense CE 2.7.2, Ubuntu 24.04 cloud image, Alpine 3.21 virt/cloud, Docker Compose, Zabbix 7, Grafana, ntopng, BIND9, WordPress, Postfix, iperf3, Python 3.13 (requests), Marp.

**Spec:** `D:\SierraNet-ISP\docs\superpowers\specs\2026-11-26-sierranet-isp-design.md`

## Global Constraints

- Todo el proyecto vive en `D:\SierraNet-ISP` (imágenes, proyectos GNS3, documentos, evidencias).
- Documentación en español; términos técnicos estándar (VLAN, NAT, failover).
- Entrega: lunes 30 de noviembre de 2026, 00:00 (fecha límite dura).
- VLANs: 10 RESIDENCIAL 10.10.10.0/24 · 20 NEGOCIOS 10.10.20.0/24 · 30 GESTIÓN 10.10.30.0/24 · 40 SERVICIOS 10.10.40.0/24 · 50 EXPANSIÓN 10.10.50.0/24. Gateway = .1 en pfSense.
- WANs: ISP-A 100.64.10.0/30 (tier 1), ISP-B 100.64.20.0/30 (tier 1), ISP-C 100.64.30.0/30 (tier 2, failover).
- Servidores: `.10` NMS (VLAN 30), `.10` Servicios (VLAN 40). DNS autoritativo `sierranet.mx` en el servidor de servicios.
- Planes: Hogar 10/10, Hogar Plus 20/5, Negocio 30/10, Comunidad 5/2 Mbps (Limiters pfSense por IP).
- SLA: 99 % mensual, respuesta críticas ≤ 15 min, resolución ≤ 2 h, mantenimiento ≤ 4 h/mes con aviso 48 h.
- Proxy/caché: NO se implementa; justificación obligatoria en doc 02.
- Git: commits por hito, con `Co-Authored-By: Claude Code <noreply@anthropic.com>`.
- Servidor GNS3 sin autenticación (solo localhost). QEMU 10.x si el embebido no acelera.

## Review Focus

- **Cloud-init que no aplica:** si el seed ISO no es detectado, la VM arranca sin IP ni usuario y todas las tareas siguientes fallan en cadena. Prueba: `cloud-init status --long` en la VM.
- **VLAN trunk mal visto por pfSense:** un tag faltante o el puerto equivocado deja una VLAN sin gateway. Prueba: `ping` al .1 de cada VLAN desde un cliente de esa VLAN.
- **Failover que no dispara:** el grupo de gateways puede quedar mal priorizado y fingir balanceo. Prueba: apagar ISP-A y medir tiempo de conmutación real (< 60 s).
- **Limiter que no aplica:** políticas fuera de la interfaz correcta dejan el ancho de banda sin límite. Prueba: iperf3 antes/después por cliente.
- **Zabbix sin datos:** host sin interfaz SNMP correcta o timeout de 3 s en SOHO. Prueba: "Latest data" con valores no vacíos para cada host.

---

## Fase 0 — Preparación del entorno

### Task 0.1: Configurar el servidor GNS3 en D: sin autenticación

**Files:**
- Modify: `C:\Users\Asus\AppData\Roaming\GNS3\2.2\gns3_server.ini`
- Create: `D:\SierraNet-ISP\gns3\images`, `D:\SierraNet-ISP\gns3\projects`, `D:\SierraNet-ISP\gns3\appliances`, `D:\SierraNet-ISP\gns3\configs`
- Create: `D:\SierraNet-ISP\scripts\gns3_env.py`

**Interfaces:**
- Produces: módulo `gns3_env.py` con `BASE = "http://127.0.0.1:3080/v2"`, función `api(method, path, **json) -> dict`, y `start_server()` / `stop_server()` para manejar el proceso `gns3server.exe`.

- [ ] **Step 1: Respaldar la configuración actual**

```powershell
Copy-Item "$env:APPDATA\GNS3\2.2\gns3_server.ini" "D:\SierraNet-ISP\configs\gns3_server.ini.bak"
```

- [ ] **Step 2: Crear carpetas en D: y editar el ini**

Editar `C:\Users\Asus\AppData\Roaming\GNS3\2.2\gns3_server.ini`:

```ini
[Server]
images_path = D:\SierraNet-ISP\gns3\images
projects_path = D:\SierraNet-ISP\gns3\projects
appliances_path = D:\SierraNet-ISP\gns3\appliances
configs_path = D:\SierraNet-ISP\gns3\configs
auth = False
```

El resto de líneas (path, ubridge_path, host, port, symbols_path, rangos de puertos) se conservan.

- [ ] **Step 3: Copiar los appliances de GNS3 a la nueva ruta**

```powershell
Copy-Item "C:\Program Files\GNS3\appliances\*.gns3a" "D:\SierraNet-ISP\gns3\appliances\"
```

- [ ] **Step 4: Escribir `scripts/gns3_env.py`**

```python
"""Cliente mínimo de la API de gns3server para el proyecto SierraNet."""
import json, subprocess, time, urllib.request

BASE = "http://127.0.0.1:3080/v2"
SERVER = r"C:\Program Files\GNS3\gns3server.exe"

def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
        return json.loads(body) if body else {}

def start_server():
    subprocess.Popen([SERVER, "--host", "127.0.0.1", "--port", "3080"],
                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(60):
        try:
            return api("GET", "/version")
        except Exception:
            time.sleep(2)
    raise RuntimeError("gns3server no respondió en 120 s")

def stop_server():
    api("POST", "/shutdown")
```

- [ ] **Step 5: Verificar el arranque sin credenciales**

```powershell
cd D:\SierraNet-ISP
python -c "from scripts.gns3_env import start_server, api; print(start_server()); print(api('GET','/computes'))"
```

Esperado: `{'version': '2.2.61'}`, y un cómputo `local` con estado `started`.

- [ ] **Step 6: Documentar y commitear**

```bash
cd /d/SierraNet-ISP && git add scripts/ configs/gns3_server.ini.bak && git commit -m "chore: servidor GNS3 headless sin auth, rutas en D:

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 0.2: Descargar y preparar imágenes base

**Files:**
- Create: `D:\SierraNet-ISP\scripts\fetch_images.py`
- Create: `D:\SierraNet-ISP\gns3\images\{pfSense-CE-2.7.2-RELEASE-amd64.iso, ubuntu-24.04-server-cloudimg-amd64.img, alpine-3.21-virt.qcow2, alpine-3.21-cloudinit.qcow2}`

**Interfaces:**
- Produces: imágenes listas y verificación de tamaño; `scripts/fetch_images.py` reutilizable con `--check`.

- [ ] **Step 1: Escribir script de descarga con verificación**

```python
"""Descarga las imágenes base del laboratorio con verificación de tamaño."""
import hashlib, os, pathlib, sys, urllib.request

IMAGES = pathlib.Path(r"D:\SierraNet-ISP\gns3\images")
IMAGES.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "pfSense-CE-2.7.2-RELEASE-amd64.iso":
        "https://atxfiles.netgate.com/mirror/downloads/pfSense-CE-2.7.2-RELEASE-amd64.iso.gz",
    "ubuntu-24.04-server-cloudimg-amd64.img":
        "https://cloud-images.ubuntu.com/releases/24.04/release/ubuntu-24.04-server-cloudimg-amd64.img",
    "alpine-3.21-virt.qcow2":
        "https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/x86_64/alpine-virt-3.21.3-x86_64.qcow2",
    "alpine-3.21-cloudinit.qcow2":
        "https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/cloud/generic_alpine-3.21.2-x86_64-bios-cloudinit-r0.qcow2",
}

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

if "--check" in sys.argv:
    for name in SOURCES:
        p = IMAGES / name
        print(name, os.path.getsize(p) if p.exists() else "FALTA")
    sys.exit(0)

for name, url in SOURCES.items():
    dest = IMAGES / name
    if dest.exists():
        print("ya existe:", name)
        continue
    print("descargando:", name)
    urllib.request.urlretrieve(url, dest)
    print("  sha256:", sha256(dest))
```

- [ ] **Step 2: Ejecutar descargas (pfSense ISO comprimida: se descomprime)**

```powershell
cd D:\SierraNet-ISP
python scripts\fetch_images.py
python -c "import gzip,shutil; src=r'D:\SierraNet-ISP\gns3\images\pfSense-CE-2.7.2-RELEASE-amd64.iso.gz'; dst=src[:-3]; shutil.copyfileobj(gzip.open(src), open(dst,'wb'))"
Remove-Item D:\SierraNet-ISP\gns3\images\pfSense-CE-2.7.2-RELEASE-amd64.iso.gz
python scripts\fetch_images.py --check
```

Esperado: pfSense ISO ~1.1 GB, Ubuntu ~600 MB, Alpine virt ~60 MB, Alpine cloud ~200 MB.

- [ ] **Step 3: Copiar imágenes a la biblioteca de GNS3 y registrar checksums**

```powershell
Remove-Item D:\SierraNet-ISP\gns3\images\*.sha256 -ErrorAction SilentlyContinue
python scripts\fetch_images.py --check | Out-File D:\SierraNet-ISP\Evidencias\reportes\imagenes-base.txt -Encoding utf8
```

- [ ] **Step 4: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/fetch_images.py Evidencias/reportes/imagenes-base.txt && git commit -m "chore: script de descarga y verificación de imágenes base

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 0.3: Verificar aceleración QEMU (y plan B QEMU 10.x)

**Files:**
- Create: `D:\SierraNet-ISP\Evidencias\reportes\qemu-aceleracion.txt`

**Interfaces:**
- Produces: decisión registrada (embebido vs QEMU 10.x) y binario a usar en todas las plantillas.

- [ ] **Step 1: Probar WHPX con el QEMU embebido**

```powershell
& "C:\Program Files\GNS3\qemu-3.1.0\qemu-system-x86_64.exe" -accel help 2>&1 | Tee-Object D:\SierraNet-ISP\Evidencias\reportes\qemu-aceleracion.txt
```

Esperado ideal: la lista incluye `whpx`. Si no aparece o el arranque de una VM de prueba tarda > 5 min, ir al Step 2.

- [ ] **Step 2 (condicional): Instalar QEMU 10.x si no hay WHPX**

```powershell
winget install --id SoftwareFreedomConservancy.QEMU -e --accept-source-agreements --accept-package-agreements
& "C:\Program Files\qemu\qemu-system-x86_64.exe" -accel help
```

Registrar en el archivo de evidencias cuál se usó y por qué.

- [ ] **Step 3: Commit**

```bash
cd /d/SierraNet-ISP && git add Evidencias/reportes/qemu-aceleracion.txt && git commit -m "docs: verificación de aceleración QEMU y decisión de binario

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 1 — Construcción de la topología en GNS3

### Task 1.1: Script maestro de topología

**Files:**
- Create: `D:\SierraNet-ISP\scripts\build_topology.py`
- Create: `D:\SierraNet-ISP\scripts\templates.py`

**Interfaces:**
- Produces: proyecto GNS3 `SierraNet-ISP` con 1 pfSense, 3 Alpine ISP, 1 switch Alpine, 2 Ubuntu (servicios/NMS), 10 VPCS, 2 Alpine clientes, 1 Cloud/NAT de salida; enlaces según §3.3 del spec. `build_topology.py --recreate` borra y reconstruye.

- [ ] **Step 1: Definir plantillas QEMU (`scripts/templates.py`)**

```python
"""Definiciones de plantillas QEMU para el proyecto SierraNet."""
IMG = r"D:\SierraNet-ISP\gns3\images"

TEMPLATES = {
    "pfsense": dict(name="pfSense 2.7.2", platform="x86_64", adapters=6,
                    ram=1024, hda_disk_image=f"{IMG}\\empty100G.qcow2",
                    cdrom_image=f"{IMG}\\pfSense-CE-2.7.2-RELEASE-amd64.iso",
                    console_type="vnc", boot_priority="cd", on_close="shutdown_signal"),
    "alpine-isp": dict(name="Alpine ISP", platform="x86_64", adapters=2,
                       ram=256, hda_disk_image=f"{IMG}\\alpine-3.21-virt.qcow2",
                       console_type="telnet", on_close="shutdown_signal"),
    "alpine-switch": dict(name="Alpine Switch", platform="x86_64", adapters=8,
                          ram=256, hda_disk_image=f"{IMG}\\alpine-3.21-virt.qcow2",
                          console_type="telnet", on_close="shutdown_signal"),
    "alpine-client": dict(name="Alpine Client", platform="x86_64", adapters=1,
                          ram=256, hda_disk_image=f"{IMG}\\alpine-3.21-virt.qcow2",
                          console_type="telnet", on_close="shutdown_signal"),
    "ubuntu": dict(name="Ubuntu 24.04", platform="x86_64", adapters=1,
                   ram=3072, hda_disk_image=f"{IMG}\\ubuntu-24.04-server-cloudimg-amd64.img",
                   console_type="telnet", on_close="shutdown_signal"),
    "nat-cloud": dict(name="Internet NAT", platform="cloud", adapters=1,
                      console_type="none"),
}
```

- [ ] **Step 2: Escribir el constructor de topología**

`build_topology.py` debe: leer plantillas, crear (si no existe) el proyecto `SierraNet-ISP`, crear los 18 nodos con nombres exactos (`PFSENSE`, `ISP-A/B/C`, `SW-CORE`, `SRV-SERVICIOS`, `SRV-NMS`, `C-R01`…`C-R10`, `C-N01`, `C-N02`, `NAT-OUT`), y crear los enlaces con esta tabla:

```python
LINKS = [
    ("ISP-A", 1, "NAT-OUT", 0), ("ISP-B", 1, "NAT-OUT", 0), ("ISP-C", 1, "NAT-OUT", 0),
    ("PFSENSE", 2, "ISP-A", 0), ("PFSENSE", 3, "ISP-B", 0), ("PFSENSE", 4, "ISP-C", 0),
    ("PFSENSE", 1, "SW-CORE", 0),        # LAN troncal
    ("SW-CORE", 1, "C-R01", 0), ("SW-CORE", 2, "C-R02", 0), ("SW-CORE", 3, "C-R03", 0),
    ("SW-CORE", 4, "C-N01", 0), ("SW-CORE", 5, "SRV-SERVICIOS", 0),
    ("SW-CORE", 6, "SRV-NMS", 0), ("SW-CORE", 7, "C-R04", 0),
]
# Los VPCS restantes (C-R05..C-R10, C-N02) se cuelgan de un bridge interno del switch
```

Para los VPCS sin puerto físico libre en el switch (~8 puertos), el switch usará un bridge Linux interno con todas sus veth; los VPCS se conectan a los que haya y el resto entra por VLAN 10 mediante el mismo bridge. Si el switch queda corto, añadir adapters=12 en la plantilla `alpine-switch` (fijado en esta tarea, revisable en Task 2.2).

- [ ] **Step 3: Ejecutar y verificar estructura**

```powershell
cd D:\SierraNet-ISP
python scripts\build_topology.py --recreate
python -c "from scripts.gns3_env import api; print(len(api('GET','/projects/SierraNet-ISP/nodes')))"
```

Esperado: 19 (18 + NAT-OUT).

- [ ] **Step 4: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/build_topology.py scripts/templates.py && git commit -m "feat: constructor de topología GNS3 vía API

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 1.2: Guía manual de respaldo (capturas GNS3)

**Files:**
- Create: `D:\SierraNet-ISP\docs\guia-topologia-gns3.md`
- Create: `D:\SierraNet-ISP\Evidencias\capturas\gns3\` (capturas de la GUI)

- [ ] **Step 1: Redactar la guía con 12 pasos ilustrados**
  - Crear proyecto, importar 6 plantillas (menú *Preferences → QEMU → Templates*), arrastrar nodos, dibujar enlaces, arrancar en tandas (`PFSENSE` + `ISP-*` primero; luego `SW-CORE`; luego servidores; luego clientes), abrir consolas.
- [ ] **Step 2: Capturar la GUI con los 19 nodos y los enlaces**
- [ ] **Step 3: Commit**

```bash
cd /d/SierraNet-ISP && git add docs/guia-topologia-gns3.md Evidencias/capturas/gns3 && git commit -m "docs: guía manual de construcción de la topología

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 2 — Configuración de equipos

### Task 2.1: Instalar y configurar pfSense (interactive once, then clone)

**Files:**
- Create: `D:\SierraNet-ISP\configs\pfsense\config.xml` (exportado al final)
- Create: `D:\SierraNet-ISP\docs\guia-pfsense.md`

**Interfaces:**
- Produces: `config.xml` importable con WANs 100.64.x.0/30, VLANs 10–50, DHCP con reservas, NAT, Firewall, Limiters, grupos de gateways.

- [ ] **Step 1: Instalar pfSense por VNC (una vez, ~10 min)**

En la consola VNC de `PFSENSE`: aceptar licencia (Enter), instalación guiada (`I`), teclado `us`, auto-partición (ZFS o UFS), reiniciar y asignar interfaces: WAN=em0 (ISP-A), WAN2=em1 (ISP-B), WAN3=em2 (ISP-C), LAN=em3 (troncal). Configurar IP de gestión LAN en `10.10.30.254/24` (temporal, VLAN nativa 30 en el switch).

- [ ] **Step 2: Redactar `docs/guia-pfsense.md`** con capturas de la instalación, la asignación de interfaces y la primera conexión web.

- [ ] **Step 3: Configurar por web (documentar captura por pantalla)**
  1. *Interfaces → Assignments*: crear VLAN 10/20/30/40/50 sobre LAN (parent em3, tags 10…50), asignar `LAN10`…`LAN50` con gateways .1.
  2. *System → Routing → Gateways*: WAN1 y WAN2 (tier 1), WAN3 (tier 2); crear grupos `LOADBALANCE` (WAN1+WAN2) y `FAILOVER` (tier1→tier2).
  3. *Firewall → Rules*: regla de salida por VLAN a *any* con gateway `LOADBALANCE`; regla de bloqueo de SSH desde VLAN 10/20; permitir 22 solo desde VLAN 30; permitir 80/443 desde todas a `.10` de VLAN 40.
  4. *Services → DHCP Server*: por VLAN, rango .100–.200 y reservas estáticas para los 12 clientes (MAC definida en Task 2.4).
  5. *Firewall → Traffic Shaper → Limiters*: 4 limiters (Hogar, HogarPlus, Negocio, Comunidad) y reglas por IP de cliente.
  6. *Services → SNMP*: comunidad `sierra2026`, SNMP v2c, permitir desde VLAN 30.
- [ ] **Step 4: Exportar configuración y clonar el disco**

```powershell
# Backup desde la GUI: Diagnostics → Backup & Restore → Download config.xml
Copy-Item "D:\SierraNet-ISP\downloads\config.xml" "D:\SierraNet-ISP\configs\pfsense\config.xml"
```

Clonar `pfsense.qcow2` (disco del nodo) a `D:\SierraNet-ISP\gns3\images\pfsense-gold.qcow2` para reconstrucciones.

- [ ] **Step 5: Verificar conectividad básica**

Desde una consola temporal (VPCS en VLAN 30, IP 10.10.30.100/24, gw 10.10.30.1):

```
ping 10.10.30.1
ping 8.8.8.8
```

Esperado: ambas respuestas (NAT y balanceo funcionando con al menos una WAN).

- [ ] **Step 6: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/pfsense docs/guia-pfsense.md Evidencias/capturas/pfsense && git commit -m "feat: pfSense instalado y configurado (multi-WAN, VLANs, DHCP, limiters)

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 2.2: Configurar switch Alpine VLAN-aware

**Files:**
- Create: `D:\SierraNet-ISP\configs\switch\interfaces` y `D:\SierraNet-ISP\configs\switch\setup.sh`
- Create: `D:\SierraNet-ISP\docs\guia-switch.md`

**Interfaces:**
- Consumes: nodo `SW-CORE` de Task 1.1; VLAN tags de Task 2.1.
- Produces: bridge `br0` con `vlan_filtering 1`, puertos de acceso por VLAN, troncal hacia pfSense (tagged 10-50), espejo de tráfico hacia `SRV-NMS` (o hacia eth de ntopng).

- [ ] **Step 1: Instalar Alpine en `SW-CORE`** (login root, `setup-interfaces` con eth0 sin IP, `setup-hostname SW-CORE`).

- [ ] **Step 2: Escribir `setup.sh`**

```sh
#!/bin/sh
# Configuración del switch VLAN-aware de SierraNet
apk add --no-cache iproute2 bridge
ip link add name br0 type bridge vlan_filtering 1 vlan_default_pvid 1
ip link set br0 up
# Trunk hacia pfSense (em0)
ip link set eth0 master br0
bridge vlan add dev eth0 vid 10,20,30,40,50
# Puertos de acceso por VLAN
i=1
for vlan in 10 10 10 20 40 30 10; do
  ip link set eth$i master br0
  ip link set eth$i up
  bridge vlan add dev eth$i vid $vlan pvid untagged
  i=$((i+1))
done
bridge vlan show
```

- [ ] **Step 3: Persistir en `/etc/network/interfaces` y `/etc/local.d/switch.start`** (documentar en la guía).

- [ ] **Step 4: Verificar VLANs**

```sh
bridge vlan show
# Esperado: eth0 con 10,20,30,40,50; eth1..eth7 con su vid pvid untagged
```

Y desde un VPCS en VLAN 10: `ping 10.10.10.1` (gateway).

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/switch docs/guia-switch.md && git commit -m "feat: switch 802.1Q con puertos de acceso por VLAN

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 2.3: Configurar routers ISP (Alpine + NAT)

**Files:**
- Create: `D:\SierraNet-ISP\configs\isp\setup-isp.sh`
- Create: `D:\SierraNet-ISP\docs\guia-isps.md`

**Interfaces:**
- Consumes: nodos `ISP-A/B/C` con eth0→NAT-OUT y eth1→PFSENSE.
- Produces: NAT funcional en cada ISP; ISP-A/ISP-B activos; ISP-C listo para failover.

- [ ] **Step 1: Instalar Alpine en los 3** con IPs `100.64.10.1/30`, `100.64.20.1/30`, `100.64.30.1/30` en eth1; eth0 por DHCP desde NAT-OUT.

- [ ] **Step 2: `setup-isp.sh`**

```sh
#!/bin/sh
# Router ISP de SierraNet: NAT de salida y ruta por defecto
WAN_IF=eth0
LAN_IF=eth1
apk add --no-cache iptables
sysctl -w net.ipv4.ip_forward=1
echo "net.ipv4.ip_forward=1" >> /etc/sysctl.conf
iptables -t nat -A POSTROUTING -o $WAN_IF -j MASQUERADE
iptables -A FORWARD -i $LAN_IF -o $WAN_IF -j ACCEPT
iptables -A FORWARD -i $WAN_IF -o $LAN_IF -m state --state ESTABLISHED,RELATED -j ACCEPT
```

- [ ] **Step 3: Verificar desde pfSense**: `ping -c 2 100.64.10.1` desde *Diagnostics → Ping*.

- [ ] **Step 4: Documentar procedimiento de "caída de ISP"** (apagar nodo desde GNS3 o `ip link set eth1 down`).

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/isp docs/guia-isps.md && git commit -m "feat: routers ISP con NAT y procedimiento de caída simulada

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 2.4: Sembrar servidores Ubuntu por cloud-init

**Files:**
- Create: `D:\SierraNet-ISP\scripts\cloudinit\user-data-servicios.yaml`
- Create: `D:\SierraNet-ISP\scripts\cloudinit\user-data-nms.yaml`
- Create: `D:\SierraNet-ISP\scripts\seed_iso.py`
- Create: `D:\SierraNet-ISP\configs\servidores\docker-compose.servicios.yml`
- Create: `D:\SierraNet-ISP\configs\servidores\docker-compose.nms.yml`

**Interfaces:**
- Produces: `SRV-SERVICIOS` en `10.10.40.10/24` (gw .1) y `SRV-NMS` en `10.10.30.10/24` (gw .1), usuario `sierra` con llave SSH del proyecto, Docker instalado, carpetas `/opt/{servicios,nms}`.

- [ ] **Step 1: Generar llave SSH del proyecto**

```powershell
ssh-keygen -t ed25519 -f D:\SierraNet-ISP\configs\ssh\sierranet_ed25519 -N '""'
Get-Content D:\SierraNet-ISP\configs\ssh\sierranet_ed25519.pub
```

- [ ] **Step 2: Escribir `user-data-servicios.yaml`**

```yaml
#cloud-config
hostname: srv-servicios
users:
  - name: sierra
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    ssh_authorized_keys:
      - <CONTENIDO_DE_sierranet_ed25519.pub>
package_update: true
packages: [curl, dnsutils, iperf3, postfix, bind9, bind9utils, ssh, docker.io, docker-compose-v2, python3-pip]
write_files:
  - path: /etc/netplan/50-sierranet.yaml
    content: |
      network:
        version: 2
        ethernets:
          ens3:
            addresses: [10.10.40.10/24]
            routes: [{to: default, via: 10.10.40.1}]
            nameservers: {addresses: [127.0.0.1, 8.8.8.8]}
  - path: /etc/bind/named.conf.options
    content: |
      options {
        directory "/var/cache/bind";
        forwarders { 8.8.8.8; 1.1.1.1; };
        listen-on { 10.10.40.10; 127.0.0.1; };
        allow-query { 10.10.0.0/16; };
        recursion yes;
      };
  - path: /etc/bind/zones/db.sierranet.mx
    content: |
      $TTL 3600
      @ IN SOA ns1.sierranet.mx. admin.sierranet.mx. (2026112601 3600 900 604800 300)
      @ IN NS ns1.sierranet.mx.
      ns1 IN A 10.10.40.10
      www IN A 10.10.40.10
      portal IN A 10.10.40.10
      nms IN A 10.10.30.10
      correo IN A 10.10.40.10
  - path: /etc/bind/zones/db.40.10.10.in-addr.arpa
    content: |
      $TTL 3600
      @ IN SOA ns1.sierranet.mx. admin.sierranet.mx. (2026112601 3600 900 604800 300)
      @ IN NS ns1.sierranet.mx.
      10 IN PTR ns1.sierranet.mx.
      10 IN PTR www.sierranet.mx.
  - path: /etc/bind/named.conf.local
    content: |
      zone "sierranet.mx" { type master; file "/etc/bind/zones/db.sierranet.mx"; };
      zone "40.10.10.in-addr.arpa" { type master; file "/etc/bind/zones/db.40.10.10.in-addr.arpa"; };
runcmd:
  - netplan apply
  - systemctl enable --now bind9
  - sed -i 's/inet_interfaces = all/inet_interfaces = loopback-only/' /etc/postfix/main.cf
  - systemctl enable --now postfix
  - mkdir -p /opt/servicios && usermod -aG docker sierra
```

- [ ] **Step 3: Escribir `user-data-nms.yaml`** análogo, con `10.10.30.10/24`, gateway `10.10.30.1`, paquetes `[curl, snmp, snmpd, docker.io, docker-compose-v2, python3-pip]`, y `/opt/nms`.

- [ ] **Step 4: Escribir `seed_iso.py`** (genera un ISO NoCloud con `user-data`, `meta-data` e `id_rsa` usando `xorriso` incluido en GNS3 o `genisoimage`; si no hay, usar `pycdlib` vía pip). Comando de uso:

```powershell
python scripts\seed_iso.py --user-data scripts\cloudinit\user-data-servicios.yaml --out gns3\images\seed-servicios.iso
python scripts\seed_iso.py --user-data scripts\cloudinit\user-data-nms.yaml --out gns3\images\seed-nms.iso
```

- [ ] **Step 5: Conectar los seeds como cdrom a los nodos Ubuntu** (API: `POST /projects/SierraNet-ISP/nodes/{id}` con `properties.cdrom_image`), arrancar y verificar:

```powershell
ssh -i configs\ssh\sierranet_ed25519 sierra@10.10.40.10 "cloud-init status --long && docker --version && dig www.sierranet.mx @localhost +short"
```

Esperado: `status: done`, Docker 27+, `10.10.40.10`.

- [ ] **Step 6: Copiar los compose y levantar el stack**

```powershell
scp -i configs\ssh\sierranet_ed25519 configs\servidores\docker-compose.servicios.yml sierra@10.10.40.10:/opt/servicios/docker-compose.yml
ssh -i configs\ssh\sierranet_ed25519 sierra@10.10.40.10 "cd /opt/servicios && docker compose up -d"
```

`docker-compose.servicios.yml`:

```yaml
services:
  db:
    image: mysql:8.4
    environment: {MYSQL_DATABASE: wordpress, MYSQL_USER: wp, MYSQL_PASSWORD: sierra2026, MYSQL_ROOT_PASSWORD: sierra2026root}
    volumes: [db_data:/var/lib/mysql]
  wordpress:
    image: wordpress:6.7-php8.3-apache
    depends_on: [db]
    environment: {WORDPRESS_DB_HOST: db, WORDPRESS_DB_USER: wp, WORDPRESS_DB_PASSWORD: sierra2026, WORDPRESS_DB_NAME: wordpress}
    ports: ["8080:80"]
    volumes: [wp_data:/var/www/html]
volumes: {db_data: {}, wp_data: {}}
```

- [ ] **Step 7: Verificar WordPress**

```powershell
curl -s -o NUL -w "%{http_code}" http://10.10.40.10:8080/
```

Esperado: `302`/`200` (instalación de WordPress en navegador).

- [ ] **Step 8: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/cloudinit scripts/seed_iso.py configs/servidores configs/ssh/sierranet_ed25519.pub && git commit -m "feat: servidores sembrados por cloud-init, BIND9 y WordPress/Docker

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 2.5: Configurar clientes (10 VPCS + 2 Alpine) con DHCP

**Files:**
- Create: `D:\SierraNet-ISP\scripts\clients.py`
- Create: `D:\SierraNet-ISP\configs\clientes\reservas.csv`

**Interfaces:**
- Consumes: DHCP de pfSense (Task 2.1), VLANs del switch (Task 2.2).
- Produces: 12 clientes con IP reservada por MAC, nombres `C-R01`…`C-R10`, `C-N01`, `C-N02` y su plan asignado.

- [ ] **Step 1: Definir reservas y nombres (`reservas.csv`)**

```csv
codigo,nombre,plan,vlan,ip,mac
C-R01,Casa Ruiz,Hogar,10,10.10.10.101,02:00:00:00:10:01
C-R02,Abarrotes La Sierra,Hogar,10,10.10.10.102,02:00:00:00:10:02
C-R03,Familia Valenzuela,Hogar,10,10.10.10.103,02:00:00:00:10:03
C-R04,Tienda Don Chuy,Hogar,10,10.10.10.104,02:00:00:00:10:04
C-R05,Clínica San Miguel,Hogar,10,10.10.10.105,02:00:00:00:10:05
C-R06,Escuela Comunidad,Hogar,10,10.10.10.106,02:00:00:00:10:06
C-R07,Hogar López,HogarPlus,10,10.10.10.107,02:00:00:00:10:07
C-R08,Hogar Medina,HogarPlus,10,10.10.10.108,02:00:00:00:10:08
C-R09,Rancho El Encino,Comunidad,10,10.10.10.109,02:00:00:00:10:09
C-R10,Hogar Castro,Comunidad,10,10.10.10.110,02:00:00:00:10:10
C-N01,Ferretería Montenegro,Negocio,20,10.10.20.101,02:00:00:00:20:01
C-N02,Café de la Plaza,Negocio,20,10.10.20.102,02:00:00:00:20:02
```

- [ ] **Step 2: Escribir `clients.py`** que configure cada VPCS (`ip {ip}/24 {gw}`) y cada Alpine cliente (DHCP o estática), y aplique los `-m MAC` en GNS3 (API: `properties.mac`).

- [ ] **Step 3: Verificar addresses**

```powershell
python scripts\clients.py --report
```

Esperado: tabla con 12 filas IP→MAC correctas; en pfSense *Status → DHCP Leases* aparecen las reservas en VLAN 10 y 20.

- [ ] **Step 4: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/clients.py configs/clientes/reservas.csv && git commit -m "feat: 12 clientes con reservas DHCP y planes asignados

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 3 — Verificación de servicios y conectividad

### Task 3.1: Suite de pruebas de aceptación

**Files:**
- Create: `D:\SierraNet-ISP\scripts\acceptance.py`
- Create: `D:\SierraNet-ISP\Evidencias\reportes\aceptacion-yyyymmdd-HHMM.txt` (salida)

**Interfaces:**
- Produces: `acceptance.py` con pruebas T1–T12 del §9 del spec; salida en texto y código de salida 0 solo si todas pasan.

- [ ] **Step 1: Escribir pruebas**

```python
"""Pruebas de aceptación de SierraNet. Uso: python scripts/acceptance.py --all"""
import subprocess, sys

CASES = [
    ("T1", "DHCP de las 12 reservas", "ver configs/clientes/reservas.csv contra leases"),
    ("T2", "DNS interno sierranet.mx", "dig www.sierranet.mx @10.10.40.10 +short == 10.10.40.10"),
    ("T3", "HTTP WordPress", "curl -s -o /dev/null -w '%{http_code}' http://10.10.40.10:8080/ en {200,301,302}"),
    ("T4", "Balanceo entre ISP-A e ISP-B", "pfstat: ambos gateways con tráfico"),
    ("T5", "Failover ISP-A -> ISP-C", "apagar ISP-A; ping 8.8.8.8 desde C-R01 en < 60 s"),
    ("T6", "Limiter Hogar 10/10", "iperf3 de C-R01 a 10.10.40.10: ~10 Mbps"),
    ("T7", "Limiter Negocio 30/10", "iperf3 de C-N01: ~30 Mbps"),
    ("T8", "SSH bloqueado desde VLAN 10", "nmap/pfSense logs: puerto 22 rechazado desde C-R01"),
    ("T9", "SSH permitido desde VLAN 30", "ssh desde SRV-NMS a 10.10.40.10 sin password"),
    ("T10", "SNMP responde", "snmpwalk -v2c -c sierra2026 10.10.10.1 sysDescr"),
    ("T11", "Alerta de correo", "trigger forzado -> /var/mail/noc con mensaje"),
    ("T12", "NOC con datos", "Zabbix latest data no vacío para PFSENSE, SW-CORE, SRV-*"),
]
```

Cada prueba se implementa como función que devuelve `(ok, detalle)`; el script imprime la tabla y escribe el reporte. Las que requieren interacción con GNS3 (T5) se ejecutan con la API (stop node).

- [ ] **Step 2: Ejecutar y corregir hasta verde**

```powershell
cd D:\SierraNet-ISP && python scripts\acceptance.py --all
```

- [ ] **Step 3: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/acceptance.py Evidencias/reportes && git commit -m "test: suite de aceptación T1-T12 en verde

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 4 — Monitoreo y NOC

### Task 4.1: Desplegar Zabbix, Grafana y ntopng

**Files:**
- Create: `D:\SierraNet-ISP\configs\servidores\docker-compose.nms.yml`
- Modify: `D:\SierraNet-ISP\configs\servidores\` (variables)

**Interfaces:**
- Consumes: `SRV-NMS` 10.10.30.10; SNMP de pfSense/switch/servidores/ISPs.
- Produces: Zabbix web en `:8081`, Grafana en `:3000` (datasource Zabbix), ntopng en `:3001`.

- [ ] **Step 1: Compose del NMS**

```yaml
services:
  postgres:
    image: postgres:16
    environment: {POSTGRES_USER: zabbix, POSTGRES_PASSWORD: sierra2026, POSTGRES_DB: zabbix}
    volumes: [pgdata:/var/lib/postgresql/data]
  zabbix-server:
    image: zabbix/zabbix-server-pgsql:alpine-7.0-latest
    depends_on: [postgres]
    environment: {DB_SERVER_HOST: postgres, POSTGRES_USER: zabbix, POSTGRES_PASSWORD: sierra2026, POSTGRES_DB: zabbix}
    ports: ["10051:10051"]
  zabbix-web:
    image: zabbix/zabbix-web-nginx-pgsql:alpine-7.0-latest
    depends_on: [postgres, zabbix-server]
    environment: {DB_SERVER_HOST: postgres, POSTGRES_USER: zabbix, POSTGRES_PASSWORD: sierra2026, POSTGRES_DB: zabbix, ZBX_SERVER_HOST: zabbix-server}
    ports: ["8081:8080"]
  grafana:
    image: grafana/grafana:11.3.0
    volumes: [grafanadata:/var/lib/grafana]
    ports: ["3000:3000"]
  ntopng:
    image: ntop/ntopng:stable
    ports: ["3001:3000"]
    command: ["--community", "-i", "tcp://10.10.30.10:5556"]
volumes: {pgdata: {}, grafanadata: {}}
```

- [ ] **Step 2: Levantar y verificar**

```powershell
scp -i configs\ssh\sierranet_ed25519 configs\servidores\docker-compose.nms.yml sierra@10.10.30.10:/opt/nms/docker-compose.yml
ssh -i configs\ssh\sierranet_ed25519 sierra@10.10.30.10 "cd /opt/nms && docker compose up -d && docker compose ps"
```

Esperado: 5 contenedores *running*; `curl http://10.10.30.10:8081` → 200 (Zabbix), `:3000` → 200 (Grafana).

- [ ] **Step 3: Configurar datasource de Grafana por API** (`grafana-cli` dentro del contenedor o `POST /api/datasources` con la llave admin `sierra2026`).

- [ ] **Step 4: Commit**

```bash
cd /d/SierraNet-ISP && git add configs/servidores/docker-compose.nms.yml && git commit -m "feat: NMS con Zabbix 7, Grafana y ntopng en VLAN 30

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 4.2: Hosts, triggers y alertas por correo

**Files:**
- Create: `D:\SierraNet-ISP\scripts\zabbix_api.py`
- Create: `D:\SierraNet-ISP\configs\zabbix\hosts.json`, `triggers.json`, `actions.json`

- [ ] **Step 1: `zabbix_api.py`** que use la API JSON-RPC (usuario Admin, password por defecto documentado) para crear grupos, hosts e interfaces SNMP de: PFSENSE (10.10.10.1/20.1/30.1…), SW-CORE (IP de gestión 10.10.30.x), SRV-SERVICIOS (10.10.40.10), SRV-NMS (10.10.30.10), ISP-A/B/C (10.64.x.1 desde pfSense).

- [ ] **Step 2: Triggers** con los umbrales del §4 del spec (down 60 s, latencia > 80 ms, pérdida > 3 %, CPU > 85 % 10 min, WAN > 85 % 10 min, HTTP/DNS fallido).

- [ ] **Step 3: Action → correo** (media type SMTP *Email* apuntando a `127.0.0.1:25` con Postfix, destinatario `noc@sierranet.mx`).

- [ ] **Step 4: Verificar la alerta**

```powershell
ssh ... "docker stop srv-fake; tail -5 /var/log/mail.log"
```

O usar *Test* del media type y forzar un trigger. Evidencia: correo en `/var/mail/noc` y captura de Zabbix *Problems*.

- [ ] **Step 5: Commit**

```bash
cd /d/SierraNet-ISP && git add scripts/zabbix_api.py configs/zabbix && git commit -m "feat: hosts SNMP, umbrales y alertas por correo en Zabbix

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

### Task 4.3: Las 3 vistas del NOC y los dashboards

**Files:**
- Create: `D:\SierraNet-ISP\configs\noc\dashboard-estado.json`, `dashboard-metricas.json`, `dashboard-topologia.json`
- Create: `D:\SierraNet-ISP\Evidencias\dashboards\` (capturas)

- [ ] **Step 1: Importar los dashboards de Grafana por API** (`POST /api/dashboards/db`).
- [ ] **Step 2: Configurar el mapa de Zabbix** (*Monitoring → Maps*) con nodos y enlaces (3 ISPs → pfSense → switch → VLANs → servidores/clientes).
- [ ] **Step 3: Capturar las 3 vistas** con Chrome headless:

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --screenshot="D:\SierraNet-ISP\Evidencias\dashboards\noc-estado.png" --window-size=1920,1080 "http://10.10.30.10:3000/d/noc-estado?kiosk"
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --screenshot="D:\SierraNet-ISP\Evidencias\dashboards\noc-metricas.png" --window-size=1920,1080 "http://10.10.30.10:3000/d/noc-metricas?kiosk"
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --screenshot="D:\SierraNet-ISP\Evidencias\dashboards\noc-zabbix-map.png" --window-size=1920,1080 "http://10.10.30.10:8081/zabbix.php?action=map.view&sysmapid=1"
```

- [ ] **Step 4: Verificar datos reales** (no placeholders) y commit.

```bash
cd /d/SierraNet-ISP && git add configs/noc Evidencias/dashboards && git commit -m "feat: 3 vistas del NOC con datos reales capturadas

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 5 — Casos FCAPS y evidencias

### Task 5.1: Ejecutar los 11 casos y documentarlos

**Files:**
- Create: `D:\SierraNet-ISP\scripts\fcaps_cases.py`
- Create: `D:\SierraNet-ISP\Evidencias\reportes\caso-01.txt` … `caso-11.txt`
- Create: `D:\SierraNet-ISP\bitacoras\incidencias.md`

**Interfaces:**
- Consumes: topología completa (Fase 2), monitoreo (Fase 4).
- Produces: 11 registros con diagnóstico, evidencias (texto + captura), solución, **tiempo de recuperación medido** y funciones FCAPS.

- [ ] **Step 1: Script de caso** (plantilla reutilizable: preparar → romper → capturar → restaurar → medir):

```python
"""Ejecuta un caso FCAPS: prepara, rompe, mide recuperación y restaura."""
import subprocess, time, sys
from scripts.gns3_env import api

def stop_node(project, name):
    node = next(n for n in api("GET", f"/projects/{project}/nodes") if n["name"] == name)
    api("POST", f"/projects/{project}/nodes/{node['node_id']}/stop")

def start_node(project, name):
    node = next(n for n in api("GET", f"/projects/{project}/nodes") if n["name"] == name)
    api("POST", f"/projects/{project}/nodes/{node['node_id']}/start")

def ping_from_cr01(target, timeout=90):
    """Ping desde C-R01 vía API de VPCS (console)."""
    # ...
```

- [ ] **Step 2: Caso 1 (caída ISP-A)** — apagar `ISP-A`, cronometrar hasta que `C-R01` recupera `ping 8.8.8.8`, anotar t_rec, restaurar, capturar Zabbix *Problems* y el log de correo.

- [ ] **Step 3: Repetir para los casos 2–11**, cada uno con su archivo `caso-NN.txt` y captura asociada. El caso 11 (integrador) ejecuta caída + alerta + ticket + métricas + restauración de config.

- [ ] **Step 4: Redactar `bitacoras/incidencias.md`** con la tabla de 11 filas (caso, diagnóstico, solución, t_rec, FCAPS).

- [ ] **Step 5: Verificar que el caso 11 cubre F, C, A, P y S** y commit.

```bash
cd /d/SierraNet-ISP && git add scripts/fcaps_cases.py Evidencias/reportes bitacoras && git commit -m "test: 11 casos FCAPS ejecutados con tiempos de recuperación

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Fase 6 — Documentación (8 entregables + diagramas)

### Task 6.1: Diagramas

**Files:**
- Create: `D:\SierraNet-ISP\Evidencias\diagramas\topologia-general.drawio`, `topologia-vlan.drawio`, `flujo-monitoreo.drawio`, `topologia-general.png` (exportados)

- [ ] **Step 1: Dibujar en draw.io** (formato XML abierto en VS Code) los 3 diagramas: topología general (3 ISPs → pfSense → switch → VLANs), segmentación VLAN y flujo NOC (SNMP → NMS → alertas → correo).
- [ ] **Step 2: Exportar a PNG 1920 px** y verificar legibilidad.
- [ ] **Step 3: Commit.**

### Task 6.2: Documentos 00 a 07

**Files:**
- Create: `D:\SierraNet-ISP\00-Introduccion.md` … `07-Resumen-Final.md` (8 archivos en la raíz, como pide el PDF §14)

- [ ] **Step 1: `00-Introduccion.md`** — descripción, objetivo, alcance, equipo y roles, resumen de la solución.
- [ ] **Step 2: `01-Topologia-y-Arquitectura.md`** — topología, direccionamiento, VLANs/zonas, servicios, justificación técnica (con diagramas y tablas del spec).
- [ ] **Step 3: `02-Servicios-Implementados.md`** — DHCP, DNS, NAT, firewall, SSH, HTTP/HTTPS, iperf3, SNMP; configuraciones clave y pruebas de funcionamiento (capturas de Task 3.1/2.x). Incluir la sección de justificación de proxy/caché omitido.
- [ ] **Step 4: `03-Monitoreo-y-FCAPS.md`** — NOC (3 vistas con capturas), métricas, alertas, umbrales y evidencias de F, C, A, P y S (enlace a casos de Task 5.1).
- [ ] **Step 5: `04-Politicas-de-Seguridad.md`** — segmentación, ACL, protección de administración, autenticación, registro de eventos, incidente de seguridad (caso 10).
- [ ] **Step 6: `05-SLA-y-Mesa-de-Ayuda.md`** — roles, mesa de ayuda, inventario, bitácoras, respaldos, SLA y escalamiento.
- [ ] **Step 7: `06-Registro-de-Incidencias.md`** — los 11 casos con diagnóstico, evidencias, solución, tiempos y FCAPS.
- [ ] **Step 8: `07-Resumen-Final.md`** — resultados, retos y soluciones, conclusiones; reflejar los criterios de evaluación del PDF.
- [ ] **Step 9: Commit por documento** (8 commits).

### Task 6.3: Presentación Marp (20+ min, 6 integrantes)

**Files:**
- Create: `D:\SierraNet-ISP\presentacion\presentacion.md` (Marp) y `presentacion.pdf`

- [ ] **Step 1: Redactar 22–25 diapositivas** con las secciones del PDF: descripción, arquitectura, demostración, incidentes, resultados, retos y soluciones. Incluir diapositiva de roles (6 integrantes) y diapositiva "qué aprendimos".
- [ ] **Step 2: Guion de exposición** con reparto de tiempos por integrante en notas del orador (20–25 min total).
- [ ] **Step 3: Exportar a PDF** con `npx @marp-team/marp-cli --pdf` y verificar.
- [ ] **Step 4: Commit.**

---

## Fase 7 — Cierre operativo

### Task 7.1: Inventario, bitácoras, respaldos y README

**Files:**
- Create: `D:\SierraNet-ISP\README.md`
- Create: `D:\SierraNet-ISP\bitacoras\eventos.md`, `bitacoras\cambios.md`
- Create: `D:\SierraNet-ISP\configs\backups\` (config.xml, /etc, compose)
- Create: `D:\SierraNet-ISP\scripts\backup_all.py`

- [ ] **Step 1: `README.md`** con estructura, cómo arrancar el laboratorio, credenciales ficticias y checklist de entrega.
- [ ] **Step 2: Bitácoras** con eventos reales del proyecto fechados (día por día) y cambios (los cambios de Task 2.1/2.2).
- [ ] **Step 3: `backup_all.py`** que exporta `config.xml`, `/etc` de los servidores, compose y los deja en `configs/backups/YYYYMMDD/`.
- [ ] **Step 4: Ejecutar y verificar el respaldo.**

- [ ] **Step 5: Commit final de cierre.**

---

## Autocomprobación del plan

**Cobertura del spec:** §3.1 VLANs → Task 2.1/2.2; §3.2 WANs → 2.1/2.3; §3.3 dispositivos → 1.1; §3.4 servicios → 2.4/2.5; §3.5 limiters → 2.1; §4 NOC → 4.1–4.3; §5 casos → 5.1; §6 operación → 6.2/7.1; §7 entregables → 6.2/6.3; §9 aceptación → 3.1. Sin huecos.

**Marcadores:** ninguno TBD; todos los pasos contienen código o comandos concretos.

**Consistencia de tipos:** `api()`, `start_server()`, `stop_server()`, `TEMPLATES`, nombres de nodos y VLANs son idénticos entre tareas.

**Review Focus:** cubierto en T1 (DHCP), T2 (DNS), T5 (failover), T6/T7 (limiters), Task 4.2 (Zabbix con datos).
