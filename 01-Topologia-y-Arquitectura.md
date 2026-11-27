# 01 — Topología y Arquitectura

## 1. Visión general

SierraNet Sinaloa opera una red segmentada en cinco zonas (VLAN), con tres proveedores de Internet, un router perimetral pfSense que centraliza NAT, firewall, balanceo y failover, y una separación estricta entre el plano de servicio y el plano de gestión.

### 1.1 Topología implementada

```
                    ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
                    │    ISP-A      │  │    ISP-B      │  │    ISP-C      │
   Tier 1 (balanceo)│  Alpine+iptab │  │  Alpine+iptab │  │  Alpine+iptab │ Tier 2 (failover)
                    │ 100.64.10.1/30│  │ 100.64.20.1/30│  │ 100.64.30.1/30│
                    └───────┬───────┘  └───────┬───────┘  └───────┬───────┘
                            │ em2              │ em3              │ em4
                    ┌───────┴──────────────────┴──────────────────┴───────┐
                    │              pfSense CE 2.7.2                        │
                    │   NAT · Firewall · Multi-WAN · DHCP · SNMP · Limiters│
                    │   Gateway group LOADBALANCE (A+B) / FAILOVER (→C)    │
                    └──┬────────┬────────┬────────┬────────┬──────────┬───┘
                       │ em7    │ em6    │ em8-19 │ em5    │          │
                  ┌────┴──┐ ┌───┴────┐   │       └─MGMT─┐  │          │
                  │VLAN30 │ │VLAN40  │   │               │  │          │
                  │GESTIÓN│ │SERVICIOS│  │               │  │          │
                  │10.10.30│ │10.10.40 │  │               │  │          │
                  └───┬───┘ └───┬────┘   │               │  │          │
                      │         │        │               │  │          │
                 ┌────┴────┐ ┌──┴─────┐  │               │  │          │
                 │ SRV-NMS │ │SRV-SERV│  │               │  │          │
                 │Zabbix   │ │BIND9   │  │               │  │          │
                 │Grafana  │ │WordPress│ │               │  │          │
                 │ntopng   │ │SSH     │  │               │  │          │
                 └─────────┘ │iperf3  │  │               │  │          │
                             │Postfix │  │               │  │          │
                             └────────┘  │               │  │          │
                                         │               │  │          │
                          ┌──────────────┴─┐  ┌──────────┴──┴───────┐
                          │  VLAN 10        │  │  VLAN 20            │
                          │  RESIDENCIAL    │  │  NEGOCIOS           │
                          │  10.10.10.0/24  │  │  10.10.20.0/24      │
                          │  C-R01…C-R10    │  │  C-N01, C-N02       │
                          └─────────────────┘  └─────────────────────┘
```

## 2. Direccionamiento

### 2.1 Plan de direccionamiento interno

| VLAN | Nombre | Subred | Gateway | DHhttps rango | Propósito |
|---|---|---|---|---|---|
| 10 | RESIDENCIAL | 10.10.10.0/24 | 10.10.10.1 (em8–em17) | .100–.200 | 10 clientes residenciales |
| 20 | NEGOCIOS | 10.10.20.0/24 | 10.10.20.1 (em18–em19) | .100–.200 | 2 clientes de negocio |
| 30 | GESTIÓN | 10.10.30.0/24 | 10.10.30.1 (em7) | .100–.200 | NOC, administración SSH |
| 40 | SERVICIOS | 10.10.40.0/24 | 10.10.40.1 (em6) | .100–.200 | DNS, HTTP, correo, iperf3 |
| 50 | EXPANSIÓN | 10.10.50.0/24 | 10.10.50.1 | .100–.200 | Reservada (comunidades vecinas) |

### 2.2 Enlaces WAN

| WAN | Interfaz | IP pfSense | Gateway ISP | Rol |
|---|---|---|---|---|
| WAN1 | em2 | 100.64.10.2/30 | 100.64.10.1 | Balanceo — tier 1 |
| WAN2 | em3 | 100.64.20.2/30 | 100.64.20.1 | Balanceo — tier 1 |
| WAN3 | em4 | 100.64.30.2/30 | 100.64.30.1 | Failover — tier 2 |

### 2.3 Reservas DHCP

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

La segmentación en cinco VLAN cumple el requisito del PDF de "límites de cada zona de red" y proporciona:

- **Aislamiento de fallas**: un broadcast storm en residencial no afecta la gestión.
- **Control de acceso**: SSH solo desde gestión; los clientes no alcanzan la administración.
- **QoS diferenciada**: los limiters aplican distintas tasas por plan y zona.
- **Escalabilidad**: la VLAN 50 queda reservada para comunidades vecinas.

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
| em5 | 5 | 192.168.99.0/24 | MGMT del host (acceso del administrador) |
| em6 | 6 | 10.10.40.0/24 | SERVICIOS |
| em7 | 7 | 10.10.30.0/24 | GESTIÓN |
| em8–em17 | 8–17 | 10.10.10.0/24 | C-R01 … C-R10 (residencial) |
| em18–em19 | 18–19 | 10.10.20.0/24 | C-N01, C-N02 (negocios) |

## 5. Evidencias de esta sección

| Evidencia | Archivo |
|---|---|
| Asignación de interfaces en pfSense | `Evidencias/capturas/pfsense/cfg-14-applied.png` |
| Interfaces activas (wan→em2 … opt14→em19) | `Evidencias/capturas/pfsense/v2-applied3.png` |
| VLANs en el kernel (em1.10, em1.30) | `Evidencias/capturas/pfsense/vlans-active.png` |
| Configuración aplicada (log) | `Evidencias/capturas/pfsense/v2-conf.png` |
| ISPs respondiendo (0 % pérdida) | `Evidencias/capturas/pfsense/ping-isps2.png` |
| NAT a Internet funcionando | `Evidencias/capturas/pfsense/ping-internet.png` |

> **Nota de trazabilidad:** el diseño original contemplaba un switch Linux VLAN-aware (SW-CORE). Durante la implementación se determinó que esa VM no completaba el arranque con 17 interfaces en el hipervisor disponible, por lo que se adoptó la variante **interfaces de acceso directo en pfSense**, que preserva la segmentación y el direccionamiento, y se documenta como decisión técnica justificada (ver `07-Resumen-Final.md`, sección Retos).
