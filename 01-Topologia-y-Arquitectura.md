# 01 — Topología y Arquitectura

> **Estado del documento (28-nov-2026).** El diagrama muestra la arquitectura v2
> aprobada (spec `docs/superpowers/specs/2026-11-28-arquitectura-v2-design.md`).
> La implementación anterior usaba **bridges** dentro de pfSense en lugar de un
> switch, con 24 adaptadores, y **no tenía VLANs reales**. Ambos defectos se
> corrigen en v2; el detalle de la migración está en la especificación.

## 1. Visión general

SierraNet Sinaloa opera una red segmentada en zonas sobre **VLAN 802.1Q reales**
con tres proveedores de Internet, un router perimetral pfSense que centraliza NAT,
firewall, balanceo y failover, y una separación estricta entre el plano de servicio
y el plano de gestión.

### 1.1 Topología implementada (v2)

```
                    ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
                    │    ISP-A      │  │    ISP-B      │  │    ISP-C      │
   Tier 1 (balanceo)│ Alpine+iptabl │  │ Alpine+iptabl │  │ Alpine+iptabl │ Tier 2 (failover)
                    │ 100.64.10.1/30│  │ 100.64.20.1/30│  │ 100.64.30.1/30│
                    └───────┬───────┘  └───────┬───────┘  └───────┬───────┘
                            │ em2              │ em3              │ em4
                    ┌───────┴──────────────────┴──────────────────┴───────┐
                    │              pfSense CE 2.7.2                        │
                    │   NAT · Firewall · Multi-WAN · DHCP · SNMP · Limiters│
                    │   Gateway group LOADBALANCE (A+B) / FAILOVER (→C)    │
                    └──┬───────────────────┬────────────────────────┬─────┘
                       │ em7 (directo)     │ em8 = TRONCO 802.1Q     │
                  ┌────┴─────┐      ┌──────┴──────────────────────┐  │
                  │ SRV-NMS  │      │  SW-CORE  ethernet_switch   │  │
                  │ 10.10.30 │      │  p0 tronco · p1-10 V10      │  │
                  │ Zabbix   │      │  p11-12 V20 · p13 V40       │  │
                  │ ★ fuera  │      │  p14-23 reserva             │  │
                  │ del trunk│      └──┬──────────┬───────────┬───┘  │
                  └──────────┘    V10  │     V20  │      V40  │      │
                                  ┌────┴───┐ ┌────┴───┐ ┌─────┴────┐ │
                                  │ C-R01..│ │ C-N01  │ │SRV-SERV  │ │
                                  │ C-R10  │ │ C-N02  │ │10.10.40  │ │
                                  │10.10.10│ │10.10.20│ │DNS·HTTP  │ │
                                  └────────┘ └────────┘ └──────────┘ │
                                                                     │
        ┌────────────────────────────────────────────────────────────┘
        │ Host Windows: NOC :8081 · Grafana :3000 · GNS3 :3080
```

**Las dos decisiones que importan:**

1. **`SRV-NMS` no cuelga del switch.** Está en un puerto dedicado de pfSense
   (`em7`). Si el switch o el tronco caen, el monitoreo sigue vivo y **reporta** la
   falla; si estuviera en el switch, moriría con el paciente y no habría evidencia.
2. **Un solo tronco 802.1Q.** Es lo que permite tener un switch conmutando y a la
   vez zonas separadas con un router. Verificable con `show vlan` en el switch y
   `ifconfig` en pfSense.

## 2. Direccionamiento

### 2.1 Plan de direccionamiento interno

> **Corrección (28-nov-2026).** La tabla anterior listaba cinco VLANs sobre `em3`
> con gateways en `em8–em17`. La auditoría comprobó que **`$config['vlans'] = []`**:
> no existía ninguna VLAN. La segmentación real era por `bridge0`/`bridge1` con 12
> adaptadores en pfSense. El modelo v2 que se implementa sí usa VLAN 802.1Q reales
> sobre un tronco hacia el switch `SW-CORE`; la VLAN 50 se sustituye por puertos de
> reserva en el switch.

| VLAN | Nombre | Subred | Gateway | Rango DHCP | Propósito | Interfaz |
|---|---|---|---|---|---|---|
| 10 | RESIDENCIAL | 10.10.10.0/24 | 10.10.10.1 | .100–.150 | 10 clientes residenciales | `vlan10` sobre `em8` |
| 20 | NEGOCIOS | 10.10.20.0/24 | 10.10.20.1 | .100–.120 | 2 clientes de negocio | `vlan20` sobre `em8` |
| 40 | SERVICIOS | 10.10.40.0/24 | 10.10.40.1 | .100–.150 | DNS, HTTP, correo, iperf3 | `vlan40` sobre `em8` |
| — | GESTIÓN | 10.10.30.0/24 | 10.10.30.1 | .100–.150 | NOC, administración SSH | `em7` directo |
| — | *reserva* | — | — | — | Expansión (comunidades vecinas) | puertos `p14`–`p23` del switch |

**La zona de gestión no es una VLAN y es deliberado:** `SRV-NMS` cuelga de un
puerto dedicado de pfSense (`em7`), fuera del tronco. Así el monitoreo sobrevive a
la caída del switch y puede reportarla, que es el caso FCAPS *falla de un
dispositivo*.

### 2.2 Enlaces WAN

| WAN | Interfaz | IP pfSense | Gateway ISP | Rol |
|---|---|---|---|---|
| WAN1 | em2 | 100.64.10.2/30 | 100.64.10.1 | Balanceo — tier 1 |
| WAN2 | em3 | 100.64.20.2/30 | 100.64.20.1 | Balanceo — tier 1 |
| WAN3 | em4 | 100.64.30.2/30 | 100.64.30.1 | Failover — tier 2 |

> **Limitación estructural declarada.** Los cuatro puertos del nodo `NAT-OUT` salen
> por la **misma NIC Wi-Fi del host**, así que los tres routers ISP comparten un
> único segmento L2 y su tráfico usa la misma tarjeta. El balanceo es verificable
> en los contadores y en la conmutación de gateway de pfSense, **no** con una
> descarga real desde Internet. Se detalla en `docs/inventario.md` §6.

### 2.3 Reservas DHCP

Estas reservas existen en `configs/clientes/reservas.csv` y se materializan en
pfSense como `staticmap` en la configuración v2 (`pfsense-v2.xml`, sección 5).
En la versión anterior del laboratorio **no había ninguna `staticmap` configurada**.

| Código | Nombre | Plan | IP | MAC |
|---|---|---|---|---|
| C-R01 | Casa Ruiz | Hogar 10/10 | 10.10.10.101 | 02:00:00:00:10:01 |
| C-R02 | Abarrotes La Sierra | Hogar 10/10 | 10.10.10.102 | 02:00:00:00:10:02 |
| C-R03 | Familia Valenzuela | Hogar 10/10 | 10.10.10.103 | 02:00:00:00:10:03 |
| C-R04 | Tienda Don Chuy | Hogar 10/10 | 10.10.10.104 | 02:00:00:00:10:04 |
| C-R05 | Clínica San Miguel | Hogar 10/10 | 10.10.10.105 | 02:00:00:00:10:05 |
| C-R06 | Escuela Comunidad | Hogar 10/10 | 10.10.10.106 | 02:00:00:00:10:06 |
| C-R07 | Hogar López | HogarPlus 20/5 | 10.10.10.107 | 02:00:00:00:10:07 |
| C-R08 | Hogar Medina | HogarPlus 20/5 | 10.10.10.108 | 02:00:00:00:10:08 |
| C-R09 | Rancho El Encino | Comunidad 5/2 | 10.10.10.109 | 02:00:00:00:10:09 |
| C-R10 | Hogar Castro | Comunidad 5/2 | 10.10.10.110 | 02:00:00:00:10:10 |
| C-N01 | Ferretería Montenegro | Negocio 30/10 | 10.10.20.101 | 02:00:00:00:20:01 |
| C-N02 | Café de la Plaza | Negocio 30/10 | 10.10.20.102 | 02:00:00:00:20:02 |

## 3. Justificación técnica de las decisiones

### 3.1 pfSense como router perimetral

Se eligió **pfSense CE 2.7.2** por:

- Soporte nativo de **multi-WAN con gateway groups** (balanceo y failover por pérdida/estado).
- **NAT, firewall con estado, limiters de ancho de banda** en una sola plataforma.
- **VLAN 802.1Q** sobre el troncal, lo que permite 5 subredes con un solo enlace físico.
- Interfaz web que facilita la captura de evidencias para el proyecto.
- Gratuito, open source y ampliamente documentado (nivel académico ideal).

### 3.2 Segmentación por VLAN

La segmentación en tres VLAN cumple el requisito del PDF de "límites de cada zona de red" y proporciona:

- **Aislamiento de fallas**: un broadcast storm en residencial no afecta la gestión.
- **Control de acceso**: SSH solo desde gestión; los clientes no alcanzan la administración.
- **QoS diferenciada**: los limiters aplican distintas tasas por plan y zona.
- **Escalabilidad**: no hay VLAN 50: los puertos 14-23 del switch quedan de reserva para comunidades vecinas.

### 3.3 Balanceo y failover con tres proveedores

El modelo respeta el escenario del PDF (2 balanceo + 1 failover):

- **LOADBALANCE** (tier 1): ISP-A e ISP-B reparten el tráfico saliente.
- **FAILOVER** (tiers 1→2): si ambos tier 1 caen, ISP-C asume como respaldo.
- **Trigger `down`** en balanceo y **`downloss`** en failover: conmuta por pérdida de paquetes además de caída total.

### 3.4 Servicios en VLAN separada del NMS

Separar **servicios** (VLAN 40) de **gestión/NMS** (VLAN 30) es una práctica de seguridad: el monitoreo y la administración viven en un plano aislado, y solo el NMS puede consultar SNMP de los equipos.

### 3.5 Alta disponibilidad y respaldos

- Respaldos de `config.xml` de pfSense tras cada cambio.
- Configuraciones versionadas en Git (`configs/`).
- Scripts de reconstrucción (`build_topology.py`) para recuperar el laboratorio.

## 4. Interfaces de pfSense (mapa completo)

| Interfaz | Adapter | Red | Rol |
|---|---|---|---|
| em2 | 2 | 100.64.10.0/30 | WAN1 — ISP-A |
| em3 | 3 | 100.64.20.0/30 | WAN2 — ISP-B |
| em4 | 4 | 100.64.30.0/30 | WAN3 — ISP-C |
| em7 | 7 | 10.10.30.0/24 | GESTIÓN (puerto dedicado, sin VLAN) |
| em8 | 8 | — | TRONCO 802.1Q hacia SW-CORE p0 |
| em8.10 | 8 | 10.10.10.0/24 | VLAN 10 — residencial |
| em8.20 | 8 | 10.10.20.0/24 | VLAN 20 — negocios |
| em8.40 | 8 | 10.10.40.0/24 | VLAN 40 — servicios |

Los clientes **no** cuelgan de pfSense: cuelgan del switch `SW-CORE`, que
reparte los puertos de acceso a cada VLAN (ver `ESQUEMA.md` §4).

## 5. Evidencias de esta sección

| Evidencia | Archivo |
|---|---|
| Asignación de interfaces en pfSense | `Evidencias/capturas/pfsense/cfg-14-applied.png` |
| Interfaces activas (wan→em2 … opt14→em19) | `Evidencias/capturas/pfsense/v2-applied3.png` |
| VLANs en el kernel (em1.10, em1.30) | `Evidencias/capturas/pfsense/vlans-active.png` |
| Configuración aplicada (log) | `Evidencias/capturas/pfsense/v2-conf.png` |
| ISPs respondiendo (0 % pérdida) | `Evidencias/capturas/pfsense/ping-isps2.png` |
| NAT a Internet funcionando | `Evidencias/capturas/pfsense/ping-internet.png` |

> **Nota de trazabilidad.** La v1 usó bridges dentro de pfSense y después
> interfaces de acceso directo (24 adaptadores), porque una VM Linux con 17
> adaptadores no arrancaba. La **v2 sustituye todo eso por un switch L2 nativo
> de GNS3** (`SW-CORE`, 24 puertos) con un único tronco 802.1Q hacia `em8` de
> pfSense. El switch existe y está en la topología: 21 nodos, 22 enlaces.
> Los detalles están en `ESQUEMA.md` §3 y §4.
