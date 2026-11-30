# Inventario de infraestructura — SierraNet Sinaloa

> **Última actualización:** 28 de noviembre de 2026
> **Fuente de verdad:** `gns3/projects/<uuid>/SierraNet-ISP.gns3` + API de GNS3
> **Estado del proyecto:** `closed` · **Nodos:** 21 (objetivo v2) · **Enlaces:** 22
> Este documento se regenera en cada cambio de topología. Si discrepa del `.gns3`,
> el `.gns3` manda y este documento está mal.

---

## 1. Cómo leer el estado real

El inventario no se mantiene a mano: se extrae del proyecto. Comando exacto:

```powershell
curl -s "http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/nodes" |
  python -I -c "import sys,json; [print(f\"{n['name']:<16} {n['node_type']:<8} {n['status']:<10} ram={n.get('properties',{}).get('ram')}\") for n in json.load(sys.stdin)]"
```

Y el estado de arranque por tandas:

```powershell
python scripts\tandas.py --status
```

## 2. Inventario de dispositivos

| # | Nodo | Tipo | Tecnología | vCPU | RAM | Estado objetivo |
|---|---|---|---|---|---|---|
| 1 | `PFSENSE` | qemu | pfSense CE 2.7.2 | 1 | 768 MB | started |
| 2 | `ISP-A` | qemu | Alpine 3.21 + cloud-init | 1 | 192 MB | started |
| 3 | `ISP-B` | qemu | Alpine 3.21 + cloud-init | 1 | 192 MB | started |
| 4 | `ISP-C` | qemu | Alpine 3.21 + cloud-init | 1 | 192 MB | started |
| 5 | `SW-CORE` | ethernet_switch | Switch L2 GNS3, 24 puertos | — | 12 MB | started |
| 6 | `SRV-NMS` | qemu | Zabbix appliance 7.0.32 | 2 | 2048 MB | started |
| 7 | `SRV-SERVICIOS` | qemu | Ubuntu 24.04 cloud | 2 | 1024 MB | started |
| 8-17 | `C-R01`…`C-R10` | vpcs | VPCS 0.6.2 | — | ~0 | started |
| 18-19 | `C-N01`, `C-N02` | vpcs | VPCS 0.6.2 | — | ~0 | started |
| 20 | `NAT-OUT` | cloud | Puente a la NIC del host | — | — | started |
| 21 | `MGMT-HOST` | cloud | Puente a `Ethernet 2` | — | — | started |

**RAM configurada total:** 4 416 MB
**vCPU totales:** 8 sobre 16 hilos lógicos (i5-12500H)

## 3. Direccionamiento

| Zona | VLAN | Subred | Gateway | Interfaz pfSense |
|---|---|---|---|---|
| WAN1 (ISP-A) | — | 100.64.10.0/30 | 100.64.10.1 | `em2` |
| WAN2 (ISP-B) | — | 100.64.20.0/30 | 100.64.20.1 | `em3` |
| WAN3 (ISP-C) | — | 100.64.30.0/30 | 100.64.30.1 | `em4` |
| Gestión / NMS | — | 10.10.30.0/24 | 10.10.30.1 | `em7` |
| Servicios | 40 | 10.10.40.0/24 | 10.10.40.1 | `em6` → VLAN40 |
| Residencial | 10 | 10.10.10.0/24 | 10.10.10.1 | tronco `em8` → VLAN10 |
| Negocios | 20 | 10.10.20.0/24 | 10.10.20.1 | tronco `em8` → VLAN20 |

## 4. Servicios y en qué máquina viven

| Servicio | Máquina | Puerto | Configuración |
|---|---|---|---|
| NAT (salida) | pfSense | — | Modo automático |
| Firewall | pfSense | — | Reglas por zona |
| DHCP | pfSense | 67/68 | 4 pools + 12 reservas |
| DNS | BIND9 en SRV-SERVICIOS | 53 | Zona `sierranet.lan` |
| HTTP/HTTPS | nginx en SRV-SERVICIOS | 80/443 | Página de estado |
| SSH | SRV-SERVICIOS y pfSense | 22 | Permitido solo desde VLAN 30 |
| SNMP | pfSense | 161 | Comunidad `sierra2026` (v2c) |
| Zabbix server | SRV-NMS | 10051 | — |
| Zabbix web | SRV-NMS | 80 → host 28080 | Reenvío por `nms_nic.py` |
| QoS (limiters) | pfSense | — | 4 pipes dummynet |
| NOC | Host Windows | 8081 | `configs/servidores/noc.py` |
| Grafana | Host Windows | 3000 | Datasource Zabbix |

## 5. Puertos reservados del host

Estos rangos **no se pueden usar** para nada del laboratorio:

| Rango | Uso |
|---|---|
| 3080 | API del servidor GNS3 |
| 5000-10000 | Consolas de nodos GNS3 |
| 10000-20000 | Enlaces UDP de GNS3 |
| 5900-5908 | VNC de las QEMU |
| 28080 | Frontend Zabbix (reenvío) |
| 10050-10051 | Agente y server Zabbix (**dentro** del rango UDP: vigilar) |

## 6. Dependencias entre componentes

```
PFSENSE
 ├── depende de ISP-A/B/C para tener gateway (sin ellos no hay ruta por defecto)
 ├── depende de SW-CORE para alcanzar VLAN 10/20/40
 └── expone SNMP → consumido por SRV-NMS

SW-CORE
 └── depende de PFSENSE (tronco em8) para que las VLANs tengan gateway

SRV-NMS (em7 directo, NO por el switch)
 └── depende de PFSENSE para alcanzar los clientes
     ★ deliberado: sobrevive a la caída del switch

SRV-SERVICIOS (VLAN 40, por el switch)
 └── depende de SW-CORE y PFSENSE

C-R01…C-R10 (VLAN 10)  ─┐
C-N01, C-N02 (VLAN 20)  ─┴── dependen de SW-CORE → PFSENSE

NAT-OUT
 └── sale por la NIC Wi-Fi del host; ⚠ los 3 ISPs comparten ese segmento L2
```

## 7. Elementos retirados (archivados, no borrados)

| Elemento | Ubicación | Motivo |
|---|---|---|
| `bridge3.php` | `configs/pfsense/retirados/` | Sustituido por el switch nativo |
| `check_bridges.php` | `configs/pfsense/retirados/` | Verificaba los bridges retirados |
| `bridge2.php`, `bridgefix.php` | `configs/pfsense/retirados/` | Versiones intermedias; `bridgefix` borraba reglas |
| `ipmap.php` | `configs/pfsense/retirados/` | Hacía `$config['filter']['rule'] = array()` |
| `conf2.php` | `configs/pfsense/retirados/` | Asignaba la misma IP a 10 interfaces |
| `dedupe_vpcs.ps1`, `vpcs_dedupe.ps1` | `scripts/retirados/` | Mataban procesos VPCS necesarios |
| 12 ISOs `seed-pf-*` | `gns3/images/retiradas/` | Semillas de configuraciones superadas |

## 8. Nomenclatura: regla no negociable

Ninguna interfaz de pfSense puede llevar `-`, `_`, `.` ni espacio en su `descr`.

Un guion hace que `pfctl` lea `$WAN1-ISP-A` como la variable `$WAN1` seguida de
`-ISP-A` y **aborta la carga de las 123 reglas**. Síntoma: `pfctl -sr | wc -l` = 0
y el ping falla aunque las IPs sean correctas.

Nombres válidos: `WAN1ISPA`, `WAN2ISPB`, `WAN3ISPC`, `GESTION`, `SERVICIOS`,
`VLAN10RES`, `VLAN20NEG`, `VLAN40SRV`, `TRONCO`.
