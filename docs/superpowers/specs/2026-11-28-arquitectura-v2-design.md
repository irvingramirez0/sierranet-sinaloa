# SierraNet v2 — Rediseño de arquitectura del laboratorio ISP

> **Fecha:** 28 de noviembre de 2026
> **Estado:** aprobado por el autor · pendiente de plan de implementación
> **Sustituye a:** `2026-11-26-sierranet-isp-design.md` (arquitectura de bridges)
> **Entrega:** 30 de noviembre de 2026, 00:00

---

## 1. Problema

El laboratorio actual tiene 20 nodos y 21 enlaces, pero **solo 6 arrancados** y
**cero conectividad verificada** al inicio de esta sesión (`ping 10.10.10.101` →
100 % de pérdida). Los defectos no son de configuración, son estructurales:

| # | Defecto | Evidencia |
|---|---|---|
| 1 | Los 3 ISPs salen por la **misma NIC Wi-Fi** del host | `ports_mapping` de NAT-OUT: 4 puertos → `Wi-Fi` |
| 2 | pfSense hace de switch con **bridges de 12 puertos** | `bridge3.php`; `em8…em17` unidos en `bridge0` |
| 3 | **No hay gestión de configuración** (requisito FCAPS C) | Cero `config.xml` versionado; 9 ISOs semilla y 15 PHP sueltos |
| 4 | **No hay control de ancho de banda** (requisito 5.1) | `$config['limiters']` vacío |
| 5 | **No hay VLANs** (requisito 5.1) pese a que 4 documentos las afirman | `$config['vlans'] = []` |
| 6 | RAM sobredimensionada | NMS 4 GB + SERVICIOS 3 GB con 4,4 GB libres |
| 7 | Inconsistencias documentales | `noc.py` usa `10.10.40.1` y `WAN1-ISP-A`; IPAM dice `10.10.30.1` |

## 2. Objetivo

Convertir el laboratorio en una infraestructura que **arranque completa, se
demuestre en vivo y declare solo lo que hace**, en el tiempo disponible.

**Prioridad explícita del autor:** que funcione y se pueda mostrar con GNS3 y
Zabbix abiertos. La elegancia arquitectónica está subordinada a la demostrabilidad.

**Restricción dura:** ~28 horas hasta la entrega. Todo lo que no quepa, se descarta
y se declara como alcance no cubierto.

## 3. Decisiones aprobadas

| ID | Decisión |
|---|---|
| D1 | Alcance: **reparar + consolidar**, no reconstruir |
| D2 | **2 ISPs activos + ISP-C de respaldo**, declarando la limitación de la NIC única |
| D3 | **Un `ethernet_switch` nativo** sustituye los bridges |
| D4 | RAM de servidores: **NMS 2 GB + SERVICIOS 1 GB** |
| D5 | **Grafana en el host Windows** (:3000), no dentro del laboratorio |
| D6 | Orden: **técnico primero, documentación al final** |
| D7 | **2 VPCS de negocio** en 10.10.20.101/102 |
| D8 | **Respaldo previo** y trabajo sobre el proyecto real |
| D9 | **Demo en vivo guionizada** |

## 4. Arquitectura objetivo

### 4.1 Topología

```
        ISP-A (Alpine)        ISP-B (Alpine)        ISP-C (Alpine)
        100.64.10.1/30        100.64.20.1/30        100.64.30.1/30
        BACKUP FAILOVER            ▲                     ▲
             eth0:0                eth0                  eth0
               │                    │                     │
               └────────────────────┴─────────────────────┘
                                    │
                             NAT-OUT (cloud)
                        ⚠ una sola NIC Wi-Fi del host
                                    │
      em2 ┌─────────────────────────┴──────┐ em4
     ─────┤  pfSense CE 2.7.2   em3         │
          │  768 MB · 8 adaptadores         │
          │                                │
          │ em7 ──────► SRV-NMS 10.10.30.10│
          │             Zabbix 7.0.32·2 GB │
          │ em8 = TRONCO 802.1Q            │
     ┌────┴────────────────────────────────┴──┐
     │  SW-CORE   GNS3 ethernet_switch 24p    │
     │  p0 tronco · p1-10 VLAN10 · p11-12 V20 │
     │  p13 VLAN40 · p14-23 reserva           │
     └──┬────────────┬──────────────┬─────────┘
   VLAN10│      VLAN20│        VLAN40│
  ┌──────┴───┐ ┌─────┴────┐ ┌──────┴─────────┐
  │ C-R01..  │ │ C-N01    │ │ SRV-SERVICIOS  │
  │ C-R10    │ │ C-N02    │ │ 10.10.40.10    │
  │ .101-.110│ │.101,.102 │ │ 1024 MB        │
  │ 10 VPCS  │ │ 2 VPCS   │ │ BIND9·nginx·SSH│
  └──────────┘ └──────────┘ └────────────────┘
```

### 4.2 Las dos decisiones estructurales

**a) El NMS cuelga de un puerto dedicado de pfSense (`em7`), no del switch.**
Si el switch o el tronco fallan, el monitoreo sobrevive y puede **reportar** la
falla. Sin esto, el NMS muere con el paciente y el caso FCAPS "falla de un
dispositivo" no se puede demostrar.

**b) Un solo tronco 802.1Q (puerto 0 del switch ↔ `em8` de pfSense).**
Es lo único que permite tener un switch y a la vez zonas separadas con un router.
Convierte las VLANs de afirmación documental falsa en hecho verificable con
`ifconfig` y `ip link show`.

### 4.3 Inventario final

| # | Nodo | Tecnología | vCPU | RAM | Función |
|---|---|---|---|---|---|
| 1 | PFSENSE | QEMU / pfSense 2.7.2 | 1 | 768 | NAT, firewall, VLANs, DHCP, limiters, multi-WAN, SNMP |
| 2 | ISP-A | QEMU / Alpine 3.21 | 1 | 192 | Proveedor primario, NAT |
| 3 | ISP-B | QEMU / Alpine 3.21 | 1 | 192 | Proveedor primario, NAT |
| 4 | ISP-C | QEMU / Alpine 3.21 | 1 | 192 | Proveedor de respaldo |
| 5 | SW-CORE | GNS3 `ethernet_switch` | — | 12 | Conmutación L2, VLAN 10/20/40, tronco |
| 6 | SRV-NMS | QEMU / Zabbix appliance | 2 | 2048 | Zabbix server + web, SNMP, alertas |
| 7 | SRV-SERVICIOS | QEMU / Ubuntu 24.04 | 2 | 1024 | BIND9, nginx, SSH |
| 8-17 | C-R01…C-R10 | VPCS | — | 0 | Clientes residenciales |
| 18-19 | C-N01, C-N02 | VPCS | — | 0 | Clientes de negocio |
| 20 | NAT-OUT | cloud | — | — | Salida a la NIC del host |
| 21 | MGMT-HOST | cloud | — | — | Acceso del host a SRV-SERVICIOS |

**21 nodos** (hoy 20). Cambios de inventario:
- **Eliminar** `C-N01` y `C-N02` como QEMU (128 MB c/u) → recrear como VPCS.
- **Añadir** `SW-CORE`.
- **Reducir** PFSENSE 1024→768 MB, SRV-NMS 4096→2048 MB, SRV-SERVICIOS 3072→1024 MB.
- **Reducir** adaptadores de PFSENSE de 24 a 8.

### 4.4 Direccionamiento

| Zona | VLAN | Subred | Gateway | Puerto switch | Hosts |
|---|---|---|---|---|---|
| Residencial | 10 | 10.10.10.0/24 | 10.10.10.1 | p1–p10 (access 10) | C-R01…R10 (.101–.110) |
| Negocios | 20 | 10.10.20.0/24 | 10.10.20.1 | p11–p12 (access 20) | C-N01, C-N02 (.101, .102) |
| Gestión | — | 10.10.30.0/24 | 10.10.30.1 | directo em7 | SRV-NMS (.10) |
| Servicios | 40 | 10.10.40.0/24 | 10.10.40.1 | p13 (access 40) | SRV-SERVICIOS (.10) |
| WAN1 | — | 100.64.10.0/30 | .1 | — | pfSense .2 |
| WAN2 | — | 100.64.20.0/30 | .1 | — | pfSense .2 |
| WAN3 | — | 100.64.30.0/30 | .1 | — | pfSense .2 |

**Regla de nomenclatura (no negociable):** ninguna interfaz de pfSense puede
llevar `-`, `_`, `.` ni espacio en su `descr`. Un guion hace que `pfctl` interprete
`$WAN1-ISP-A` como `$WAN1` menos `ISP` y **aborta la carga de las 123 reglas**.
Usar `WAN1ISPA`, `WAN2ISPB`, `WAN3ISPC`, `VLAN10RES`, `VLAN20NEG`, `VLAN40SRV`,
`GESTION`, `TRONCO`.

**Reservas DHCP estáticas** (requisito: hoy no existe ningún `staticmap`):

| Host | MAC | IP | Plan |
|---|---|---|---|
| C-R01 | 02:00:00:00:10:01 | 10.10.10.101 | Hogar |
| C-R02 | 02:00:00:00:10:02 | 10.10.10.102 | Hogar |
| C-R03 | 02:00:00:00:10:03 | 10.10.10.103 | Hogar |
| C-R04 | 02:00:00:00:10:04 | 10.10.10.104 | Hogar |
| C-R05 | 02:00:00:00:10:05 | 10.10.10.105 | Hogar |
| C-R06 | 02:00:00:00:10:06 | 10.10.10.106 | Hogar |
| C-R07 | 02:00:00:00:10:07 | 10.10.10.107 | HogarPlus |
| C-R08 | 02:00:00:00:10:08 | 10.10.10.108 | HogarPlus |
| C-R09 | 02:00:00:00:10:09 | 10.10.10.109 | Comunidad |
| C-R10 | 02:00:00:00:10:10 | 10.10.10.110 | Comunidad |
| C-N01 | 02:00:00:00:20:01 | 10.10.20.101 | Negocio |
| C-N02 | 02:00:00:00:20:02 | 10.10.20.102 | Negocio |

> Los VPCS entregan su MAC de forma determinista cuando se fija con
> `ip <ip> <gw> <mask> <mac>`. Si el cliente no acepta MAC en `startup.vpc`,
> la reserva se documenta como *"IP fija en el cliente, reserva DHCP
> correspondiente creada en pfSense"* y se verifica con `dhcpd.leases`.

### 4.5 Control de ancho de banda

| Limiter | Tasa | Clientes |
|---|---|---|
| `LL_HOGAR` | 10 Mbps | C-R01…C-R06 |
| `LL_HOGARPLUS` | 20 Mbps | C-R07, C-R08 |
| `LL_COMUNIDAD` | 5 Mbps | C-R09, C-R10 |
| `LL_NEGOCIO` | 30 Mbps | C-N01, C-N02 |

Implementación: `$config['limiters']['limiter']` en pfSense + una **regla flotante
por cliente** que referencia su IP y su limiter. El límite es individual, no de
segmento, para poder demostrar el caso "cliente con consumo elevado".

**Verificación declarada honestamente:** `dnctl pipe show` (paquetes, bytes, cola,
gotas) y `pfctl -vvsr` con contadores por regla, mientras se inunda con ICMP
desde el cliente capado. **No se promete una gráfica de Mbps por cliente**: VPCS
no tiene iperf3 y no hay agente en el cliente. Si `iperf3` sigue instalado en
SRV-SERVICIOS, se añade una medida real entre segmentos.

### 4.6 Monitoreo

| Capa | Herramienta | Dónde | Aporta |
|---|---|---|---|
| Recolección | Zabbix 7.0.32 | SRV-NMS (VM) | SNMP v2c de pfSense, ICMP de 15 hosts, triggers |
| Visualización | Grafana 11.3 | Host Windows :3000 | Dashboards de disponibilidad y consumo |
| NOC operativo | `noc.py` | Host Windows :8081 | Las 3 vistas exigidas |
| Datasource | `alexanderzobnin-zabbix-app` | Host (tiene Internet) | Puente Grafana → API Zabbix |

Grafana en el host evita instalar Docker en un appliance cerrado y no consume RAM
del laboratorio. **Contrapartida aceptada:** depende del reenvío de puerto de
`nms_nic.py`, que se pierde en cada reinicio del NMS. Se automatiza en
`boot_noc.sh` para que no sea un paso manual.

### 4.7 Presupuesto de recursos

| Concepto | RAM |
|---|---|
| pfSense | 768 MB |
| ISPs ×3 | 576 MB |
| SRV-NMS | 2048 MB |
| SRV-SERVICIOS | 1024 MB |
| **Suma configurada** | **4416 MB** |
| Overhead QEMU/ubridge/gns3server | ~700 MB |
| **Total estimado** | **≈ 5,1 GB** |
| RAM libre al inicio de esta sesión | 4,4 GB |

**Requisito operativo:** durante la demo hay que cerrar **Discord (~600 MB) y
Brave (~1 GB)**. Con eso quedan ~6 GB libres. CPU: 8 vCPU sobre 16 hilos — sin
contención.

## 5. Plan de migración

Ningún paso destructivo se ejecuta sin respaldo previo verificado.

| Etapa | Acción | Verificación | h |
|---|---|---|---|
| **T0** | Respaldo: `.gns3`, `config.xml` exportado, `ipam.json`, qcow2 rotos → `respaldos/2026-11-28/` | Los archivos existen y tienen tamaño > 0 | 0,5 |
| **T1** | Parar por API, matar los 20 `vpcs.exe` huérfanos por PID, cerrar/reabrir proyecto | `(Get-Process vpcs).Count == 0` | 0,3 |
| **T2** | Crear `SW-CORE`; recablear 12 clientes y SRV-SERVICIOS a puertos del switch; pfSense a 8 adaptadores | El `.gns3` tiene 21 nodos y 22 enlaces | 1,0 |
| **T3** | pfSense: VLANs 10/20/40, IPs por interfaz, DHCP + 12 static maps, gateway groups LOADBALANCE/FAILOVER, reglas por VLAN | `ifconfig vlan0` muestra IP; `pfctl -sr \| wc -l` > 100; `dhcpd.leases` lista los 12 | 1,5 |
| **T4** | Recrear SRV-SERVICIOS desde `ubuntu-24.04-server-cloudimg-amd64.qcow2` con cloud-init nuevo: BIND9 + nginx + SSH | `dig @10.10.40.10 sierranet.lan` responde; `curl` devuelve 200 | 1,3 |
| **T5** | SRV-NMS: `xfs_repair` desde live; si falla, restaurar `SRV-NMS-ubuntu-overlay-2026-11-27.qcow2` | El login de Zabbix responde en :28080 | 1,0 |
| **T6** | Zabbix: 15 hosts (pfSense SNMP, 12 clientes ICMP, 2 servidores), triggers, 3 vistas | 15 hosts en estado *Enabled/Available* | 1,5 |
| **T7** | Limiters + reglas por cliente | `dnctl pipe show` con 4 pipes; contadores suben al inundar | 1,0 |
| **T8** | Grafana en host + datasource + 1 dashboard | Panel con datos de Zabbix | 1,0 |
| **T9** | Verificación extremo a extremo + captura de evidencias | Informe con 10/10 pruebas | 1,0 |
| **T10** | Corregir los 8 documentos y bitácoras | Ninguna afirmación no verificada | 2,0 |
| **T11** | Guion de demo + ensayo | La demo corre de principio a fin | 0,8 |
| | **Total** | | **12,9 h** |

### 5.1 Origen de cada elemento

| Elemento | Acción |
|---|---|
| PFSENSE | **Conservar**, reducir RAM y adaptadores, reconfigurar VLANs y limiters |
| ISP-A, ISP-B | **Conservar**, reinstalar `iptables` y configurar `eth0:0` de respaldo |
| ISP-C | **Conservar** como respaldo (ruta y gateway de failover) |
| SRV-NMS | **Reparar** (XFS) o restaurar respaldo |
| SRV-SERVICIOS | **Recrear** (kernel panic, disco irrecuperable) |
| C-R01…C-R10 | **Conservar** (VPCS, `startup.vpc` ya correctos) |
| C-N01, C-N02 | **Recrear** como VPCS, eliminar los QEMU |
| NAT-OUT | **Conservar**, reducido a 3 puertos (WAN-A/B/C) |
| MGMT-HOST | **Conservar**, 1 puerto (Ethernet 2) |
| SW-CORE | **Nuevo** |
| `bridge3.php`, `check_bridges.php`, `bridge2.php` | **Archivar** en `configs/pfsense/retirados/` |
| `ipmap.php`, `bridgefix.php`, `conf2.php` | **Archivar** (borran reglas o rompen direccionamiento) |
| `dedupe_vpcs.ps1`, `vpcs_dedupe.ps1` | **Retirar** (matan procesos necesarios) |
| 9 ISOs `seed-pf-*` | **Archivar** en `gns3/images/retiradas/` |
| `noc.py` | **Corregir**: IP de pfSense `10.10.30.1`, nombres sin guion |

## 6. Cobertura de requisitos

| Requisito del enunciado | Cobertura v2 |
|---|---|
| 5.1 Segmentación VLAN/zonas | VLAN 10, 20, 40 reales + zona de gestión separada |
| 5.1 ≥10 clientes activos | 12 (10 residenciales + 2 negocio) |
| 5.1 Control de ancho de banda | 4 limiters, regla por cliente |
| 5.2 DHCP/DNS/HTTP/NAT/Firewall/SSH | Todos, con prueba individual |
| 5.2 Autenticación / control de acceso | Credenciales + SSH bloqueado desde VLAN10, permitido desde VLAN30 |
| 5.3 Inventario/bitácoras/SLA/tickets | Documentos 05 y 06 existentes |
| 5.4 Monitoreo, alertas, consumo, dashboards | Zabbix + Grafana + NOC 3 vistas |
| 6 F (fallas) | Failover ISP-A; apagar switch y ver que el NMS sobrevive y alerta |
| 6 C (configuración) | `config.xml` versionado + cambio planificado documentado |
| 6 A (consumo) | Contadores por cliente y por plan |
| 6 P (desempeño) | Latencia, pérdida, disponibilidad, umbrales |
| 6 S (seguridad) | ACL por zona + incidente de seguridad documentado |
| 3 proveedores | 2 activos + 1 de respaldo, **con la limitación de la NIC única declarada** |

## 7. Fuera de alcance (declarado, no oculto)

| Elemento | Por qué se excluye |
|---|---|
| **Salida real a Internet desde el laboratorio** | NAT-OUT usa una sola NIC Wi-Fi; los 3 ISPs comparten segmento L2. Es una limitación de GNS3 + equipo host, no un defecto de configuración. Se declara en el documento de topología. |
| Balanceo de carga **medible con tráfico real** | Consecuencia del anterior: solo se puede verificar en contadores de pfSense y en la conmutación de gateway. |
| ntopng / NetFlow por cliente | Paquete no instalado y el laboratorio no tiene salida para descargarlo. |
| RADIUS / captive portal | No es requisito del enunciado; el autor lo dejó explícitamente para el final. |
| Gestión de tickets | No es requisito obligatorio; el autor lo consideró no prioritario. |
| VLAN 50 (expansión) | Se reservan puertos 14-23 del switch en vez de crear una VLAN sin hosts. |

## 8. Riesgos

| Riesgo | Prob. | Mitigación |
|---|---|---|
| El switch VLAN de GNS3 no filtra como se espera | Media | Revertir a los bridges en 20 min; `.gns3` respaldado |
| `xfs_repair` no recupera el NMS | Media | Restaurar respaldo qcow2 del 27-nov |
| No caben las VMs por RAM | Baja | Bajar NMS a 1,5 GB y SERVICIOS a 768 MB |
| Grafana no conecta al datasource | Media | El NOC Python ya cubre las 3 vistas |
| El tiempo se agota | Media | Orden estricto: red → servidores → monitoreo → QoS → Grafana → docs |

## 9. Criterios de aceptación

La entrega se considera correcta cuando **las diez** se cumplen y están capturadas:

1. `ping` a los **12 clientes** con 0 % de pérdida.
2. `ifconfig` en pfSense muestra las **3 VLANs** con su IP.
3. `pfctl -sr | wc -l` **> 100** reglas cargadas.
4. `dhcpd.leases` o `staticmap` muestra las **12 reservas**.
5. `dig @10.10.40.10 sierranet.lan` **responde**.
6. `curl http://10.10.40.10` devuelve **HTTP 200**.
7. Zabbix muestra **15 hosts** disponibles y al menos **3 triggers** configurados.
8. `dnctl pipe show` muestra los **4 limiters** y sus contadores crecen al inundar.
9. Grafana muestra **1 dashboard** con datos reales de Zabbix.
10. Con **ISP-A apagado**, pfSense conmuta a ISP-B y el ping a clientes sigue en 0 %.

## 10. Demo (guion de 6 minutos)

1. GNS3 abierto con la topología completa arrancada (21 nodos verdes).
2. `ping` a los 12 clientes desde pfSense → 0 % de pérdida.
3. `ifconfig` con las VLANs y `pfctl -sr | wc -l`.
4. Zabbix: hosts, última data, un trigger en PROBLEM.
5. Grafana: dashboard de disponibilidad.
6. Limiter en vivo: inundar desde C-R09 (5 Mbps) y mostrar la cola y las gotas.
7. Failover: apagar ISP-A → alerta en Zabbix → tráfico sigue.
8. NOC: las 3 vistas.
