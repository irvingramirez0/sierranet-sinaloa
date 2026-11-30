# Guía de instalación y configuración de pfSense (SierraNet)

> **Nodo:** PFSENSE · **Versión:** pfSense CE 2.7.2 · **Consola:** VNC
> **Última revisión:** 28 de noviembre de 2026
> **Cambios v2:** switch nativo, VLAN 802.1Q reales, limiters, 12 reservas DHCP,
> gateway groups. Antes de esta revisión, varias secciones describían
> configuraciones que **no existían** en el laboratorio.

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
10. Tras el reinicio: baud rate por defecto → **Enter**; **no** configurar VLANs en el
    asistente → **n**. Las VLANs las crea el script v2, después.

## 2. Asignación de interfaces

> **Corrección (28-nov-2026).** Esta sección asignaba `em0/em1/em2` a las WAN y
> `em3` a la LAN. La configuración real, verificada en el `.gns3`, es `em2/em3/em4`
> para las tres WAN y `em7` para la gestión, con `em8` como tronco. Si el asistente
> de consola se ejecuta con los números viejos, **todo el direccionamiento queda
> desplazado**.

Asignación correcta (se puede hacer en el asistente o dejar que `pfsense-v2.xml`
la escriba):

```
Should VLANs be set up now? [y|n]: n

WAN  (em2) ← ISP-A      100.64.10.2/30
WAN2 (em3) ← ISP-B      100.64.20.2/30
WAN3 (em4) ← ISP-C      100.64.30.2/30
LAN  (em7) ← gestión    10.10.30.1/24
```

Y después, con el script v2, se añaden las VLAN sobre el tronco `em8`:

```
vlan0 (em8, tag 10) → 10.10.10.1/24   VLAN10RES
vlan1 (em8, tag 20) → 10.10.20.1/24   VLAN20NEG
vlan2 (em8, tag 40) → 10.10.40.1/24   VLAN40SRV
```

## 3. Configuración (por consola con `pfsense-v2.xml`)

> **Cambio de método (28-nov-2026).** La versión anterior de esta guía explicaba
> cómo hacerlo a mano por la interfaz web, y la sección de VLANs describía un
> modelo sobre `em3` que **nunca se aplicó**. La configuración real se aplica con
> `configs/pfsense/pfsense-v2.xml`, que es idempotente y versionado.

```sh
# En la consola de pfSense, opción 8 (Shell), con el ISO montado:
python -I scripts/pf_apply_config.py --config configs/pfsense/pfsense-v2.xml --apply
rm -f /tmp/config.cache
/etc/rc.reload_all
```

### 3.1 VLANs sobre el tronco

Solo hay **tres** VLANs, todas sobre `em8` (el tronco al `SW-CORE`). No hay VLAN 30
ni VLAN 50: la gestión va por `em7` directo y la expansión por puertos de reserva.

| VLAN tag | Parent | `descr` | IP |
|---|---|---|---|
| 10 | `em8` | `VLAN10RES` | 10.10.10.1/24 |
| 20 | `em8` | `VLAN20NEG` | 10.10.20.1/24 |
| 40 | `em8` | `VLAN40SRV` | 10.10.40.1/24 |

### 3.2 Interfaces

| Interfaz | Medio | IPv4 | `descr` |
|---|---|---|---|
| `wan` | `em2` | 100.64.10.2/30 | `WAN1ISPA` |
| `wan2` | `em3` | 100.64.20.2/30 | `WAN2ISPB` |
| `wan3` | `em4` | 100.64.30.2/30 | `WAN3ISPC` |
| `vlan10` | VLAN 10 | 10.10.10.1/24 | `VLAN10RES` |
| `vlan20` | VLAN 20 | 10.10.20.1/24 | `VLAN20NEG` |
| `vlan40` | VLAN 40 | 10.10.40.1/24 | `VLAN40SRV` |
| `lan` | `em7` | 10.10.30.1/24 | `GESTION` |

> **Regla no negociable:** ningún `descr` lleva `-`, `_`, `.` ni espacio. Un guion
> hace que `pfctl` lea `$WAN1-ISP-A` como la variable `$WAN1` seguida de `-ISP-A`,
> falle la macro y **aborte la carga de las 123 reglas**. Síntoma exacto:
> `pfctl -sr | wc -l` devuelve `0` y el ping falla aunque las IPs sean correctas.

### 3.3 Gateways y grupos

1. **Gateways**: `GW_ISPA` (100.64.10.1), `GW_ISPB` (100.64.20.1), `GW_ISPC` (100.64.30.1).
2. **`SIERRANET_LOADBALANCE`**: `GW_ISPA` + `GW_ISPB` en tier 1.
3. **`SIERRANET_FAILOVER`**: `GW_ISPC` como respaldo.

> El script crea el **grupo antes** de los gateways a propósito: si se borran los
> gateways mientras el grupo aún los referencia, `config.xml` queda inconsistente.

### 3.4 Reglas de firewall (Firewall → Rules)

El orden importa: pf evalúa de arriba abajo y **la primera coincidencia gana**. Por
eso los `block` van antes de los `pass`.

| # | Interfaz | Acción | Origen | Destino | Proto/Puerto |
|---|---|---|---|---|---|
| 1 | `vlan10` | **block** | `vlan10` net | 10.10.30.0/24 | tcp/22 |
| 2 | `vlan20` | **block** | `vlan20` net | 10.10.30.0/24 | tcp/22 |
| 3 | `vlan10` | pass + `LL_*` | cliente concreto | any | any |
| 4 | `vlan20` | pass + `LL_*` | cliente concreto | any | any |
| 5 | `vlan10` | pass | `vlan10` net | any | any |
| 6 | `vlan20` | pass | `vlan20` net | any | any |
| 7 | `vlan40` | pass | `vlan40` net | any | any |
| 8 | `lan` | pass | `lan` net | any | any |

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

> **Corrección (28-nov-2026).** Esta sección describía cuatro limiters que
> **nunca se configuraron** (`$config['limiters']` estaba vacío). La tabla de
> abajo es el diseño que aplica `configs/pfsense/pfsense-v2.xml`; se verifica con
> `dnctl pipe show`, no por la interfaz web.
>
> **Además, los nombres llevan guion bajo, no guion.** Un guion en el nombre de un
> limiter o en el `descr` de una interfaz hace que `pfctl` aborte la carga de
> **todas** las reglas.

| Limiter | Tasa | Clientes |
|---|---|---|
| `LL_HOGAR` | 10 Mbps | C-R01 … C-R06 |
| `LL_HOGARPLUS` | 20 Mbps | C-R07, C-R08 |
| `LL_NEGOCIO` | 30 Mbps | C-N01, C-N02 |
| `LL_COMUNIDAD` | 5 Mbps | C-R09, C-R10 |

Se aplican con **una regla de firewall por cliente** (`defaultqueue` +
`ackqueue`), no por segmento, para poder demostrar el caso FCAPS *cliente con
consumo elevado* capando a un cliente concreto.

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
3. `vlan-assignments.png` — Interfaces → VLANs con las 3 VLANs (10, 20, 40).
4. `gateway-groups.png` — LOADBALANCE y FAILOVER.
5. `dhcp-leases.png` — leases de VLAN 10 y 20.
6. `limiters.png` — los 4 limiters.
7. `snmp.png` — configuración SNMP.
8. `dashboard.png` — dashboard con estados y gráficas de tráfico.
