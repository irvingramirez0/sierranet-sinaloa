# Guía de instalación y configuración de pfSense (SierraNet)

> **Nodo:** PFSENSE · **Versión:** pfSense CE 2.7.2 · **Consola:** VNC
> **Fecha:** 26 de noviembre de 2026

## 1. Instalación (una sola vez, ~10-15 min)

1. Arrancar el nodo `PFSENSE` desde GNS3 (doble clic → consola VNC).
2. En el menú de arranque, dejar el contador o pulsar **Enter**.
3. Aceptar el contrato de licencia: **A** (Accept).
4. Seleccionar **Install pfSense** → **Enter**.
5. Configurar el kernel/teclado: **Continue with default keymap** → **Enter**.
6. Particionado: **Auto (ZFS)** o **Auto (UFS)** → recomendado **Auto (UFS)** para el laboratorio.
7. Disco: seleccionar **da0** (el `empty100G.qcow2` montado).
8. Confirmar advertencia de borrado: **YES**.
9. Esperar la instalación (~5-10 min). Al terminar, **No** a abrir la shell → **Reboot**.
10. Tras el reinicio: baud rate por defecto → **Enter**; no configurar VLANs → **n**.

## 2. Asignación de interfaces (asistente de consola)

En el asistente de la consola:

```
Should VLANs be set up now? [y|n]: n
WAN (em0)  ← ISP-A      (WAN1)
WAN2 (em1) ← ISP-B
WAN3 (em2) ← ISP-C
LAN (em3)  ← SW-CORE    (troncal)
```

Resultado esperado:

```
WAN  -> em0  -> v4/DHCP/100.64.10.2
WAN2 -> em1  -> v4/DHCP/100.64.20.2
WAN3 -> em2  -> v4/DHCP/100.64.30.2
LAN  -> em3  -> v4: 10.10.30.254/24   (gestión provisional)
```

> Los ISP entregan `100.64.x.1/30`; pfSense sube como `.2` fijo por DHCP estático o por IP manual desde la web.

## 3. Configuración web (System → General, Interfaces → VLANs)

Acceder a `https://10.10.30.254` desde el NMS temporal o por consola.

### 3.1 VLANs (Interfaces → Assignments → VLANs)

| VLAN tag | Parent | Descripción |
|---|---|---|
| 10 | em3 (LAN) | RESIDENCIAL |
| 20 | em3 | NEGOCIOS |
| 30 | em3 | GESTION |
| 40 | em3 | SERVICIOS |
| 50 | em3 | EXPANSION |

### 3.2 Interfaces (Interfaces → Assignments)

| Interfaz | VLAN | IPv4 | Gateway |
|---|---|---|---|
| LAN10 | VLAN 10 | 10.10.10.1/24 | — |
| LAN20 | VLAN 20 | 10.10.20.1/24 | — |
| LAN30 | VLAN 30 | 10.10.30.1/24 | — |
| LAN40 | VLAN 40 | 10.10.40.1/24 | — |
| LAN50 | VLAN 50 | 10.10.50.1/24 | — |

> Deshabilitar la interfaz LAN nativa o dejarla sin IP para evitar bucles.

### 3.3 Gateways y grupos (System → Routing)

1. **Gateways**: WAN1 (`100.64.10.1`), WAN2 (`100.64.20.1`), WAN3 (`100.64.30.1`).
2. **Grupo LOADBALANCE**: WAN1 (tier 1), WAN2 (tier 1), trigger `Member down`.
3. **Grupo FAILOVER**: LOADBALANCE (tier 1) → WAN3 (tier 2), trigger `Packet Loss` + `Member down`.

### 3.4 Reglas de firewall (Firewall → Rules)

| Interfaz | Acción | Origen | Destino | Puerto | Gateway |
|---|---|---|---|---|---|
| LAN10 | Pass | LAN10 net | any | any | LOADBALANCE |
| LAN20 | Pass | LAN20 net | any | any | LOADBALANCE |
| LAN40 | Pass | LAN40 net | any | any | LOADBALANCE |
| LAN50 | Pass | LAN50 net | any | any | LOADBALANCE |
| LAN10 | Block (log) | LAN10 net | any | 22 | — |
| LAN20 | Block (log) | LAN20 net | any | 22 | — |
| LAN30 | Pass | LAN30 net | any | 22 | — |
| LAN10/20 | Pass | any | 10.10.40.10 | 80,443,8080 | — |

### 3.5 DHCP (Services → DHCP Server)

Por cada VLAN (LAN10, LAN20, LAN30, LAN40, LAN50):

- Rango: `.100` – `.200`
- DNS: `10.10.40.10`
- Gateway: la IP de esa VLAN

Reservas estáticas (LAN10/LAN20):

| Cliente | VLAN | IP | MAC |
|---|---|---|---|
| C-R01 | 10 | 10.10.10.101 | 02:00:00:00:10:01 |
| C-R02 | 10 | 10.10.10.102 | 02:00:00:00:10:02 |
| C-R03 | 10 | 10.10.10.103 | 02:00:00:00:10:03 |
| C-R04 | 10 | 10.10.10.104 | 02:00:00:00:10:04 |
| C-R05 | 10 | 10.10.10.105 | 02:00:00:00:10:05 |
| C-R06 | 10 | 10.10.10.106 | 02:00:00:00:10:06 |
| C-R07 | 10 | 10.10.10.107 | 02:00:00:00:10:07 |
| C-R08 | 10 | 10.10.10.108 | 02:00:00:00:10:08 |
| C-R09 | 10 | 10.10.10.109 | 02:00:00:00:10:09 |
| C-R10 | 10 | 10.10.10.110 | 02:00:00:00:10:10 |
| C-N01 | 20 | 10.10.20.101 | 02:00:00:00:20:01 |
| C-N02 | 20 | 10.10.20.102 | 02:00:00:00:20:02 |

### 3.6 Limiters (Firewall → Traffic Shaper → Limiters)

| Limiter | Banda | Mbps | Clientes |
|---|---|---|---|
| LL-Hogar | 10 | 10 | C-R01..C-R06 |
| LL-HogarPlus | 20/5 | 20 ↓ / 5 ↑ | C-R07, C-R08 |
| LL-Negocio | 30/10 | 30 ↓ / 10 ↑ | C-N01, C-N02 |
| LL-Comunidad | 5/2 | 5 ↓ / 2 ↑ | C-R09, C-R10 |

Reglas de shaper en LAN10/LAN20 con *In/Out pipe* según IP origen.

### 3.7 SNMP (Services → SNMP)

- Enable: **on**
- RO community: `sierra2026`
- Allowed networks: `10.10.30.0/24`
- System location: `SierraNet - Culiacan`
- System contact: `noc@sierranet.mx`

## 4. Verificación mínima

Desde *Diagnostics → Ping* de pfSense:

- `ping 100.64.10.1` (ISP-A), `100.64.20.1` (ISP-B), `100.64.30.1` (ISP-C).
- `ping 8.8.8.8` (salida a Internet por balanceo).

Desde un VPCS en VLAN 10 (`ip 10.10.10.101/24 10.10.10.1`):

```
ping 10.10.10.1
ping 8.8.8.8
```

## 5. Exportar el respaldo

*Diagnostics → Backup & Restore → Download* → guardar en `D:\SierraNet-ISP\configs\pfsense\config.xml`.

## 6. Capturas de evidencias

Guardar en `Evidencias\capturas\pfsense\`:

1. `instalacion-menu.png` — menú del instalador.
2. `asignacion-interfaces.png` — consola con WAN/WAN2/WAN3/LAN.
3. `vlan-assignments.png` — Interfaces → VLANs con las 5 VLANs.
4. `gateway-groups.png` — LOADBALANCE y FAILOVER.
5. `dhcp-leases.png` — leases de VLAN 10 y 20.
6. `limiters.png` — los 4 limiters.
7. `snmp.png` — configuración SNMP.
8. `dashboard.png` — dashboard con estados y gráficas de tráfico.
