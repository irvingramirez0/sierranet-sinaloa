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
| NOC: fuente de datos | API de Zabbix por el reenvío 28080 |
| Zabbix web (reenvío) | 28080 |
| Grafana | 30001 |
| Grupo de gateway por defecto | SIERRANET_LOADBALANCE |
| SNMP: interfaz de escucha | lan |

**`SNMP: interfaz de escucha`** es el campo `<bindip>` de `<snmpd>`. pfSense
solo abre UDP/161 cuando ese campo existe (`up.inc:4039-4043` migra el viejo
`bindlan` a `bindip`). Sin él, bsnmpd arranca, aparece en `pgrep`, pero deja
abierto **solo** el socket local `/var/run/snmpd.sock`: Zabbix recibe timeout y
los 442 items de interfaz se quedan sin dato aunque existan.

## 2. Subredes

| Zona | VLAN | CIDR | IP pfSense | Prefijo | Gateway nombre | Gateway IP | Interfaz lógica | Interfaz física | Pool desde | Pool hasta | Descr | Grupo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Residencial | 10 | 10.10.10.0 | 10.10.10.1 | 24 | - | - | vlan10 | em8.10 | 10.10.10.120 | 10.10.10.200 | VLAN10RES | - |
| Negocios | 20 | 10.10.20.0 | 10.10.20.1 | 24 | - | - | vlan20 | em8.20 | 10.10.20.110 | 10.10.20.200 | VLAN20NEG | - |
| Servicios | 40 | 10.10.40.0 | 10.10.40.1 | 24 | - | - | vlan40 | em8.40 | 10.10.40.100 | 10.10.40.200 | VLAN40SRV | - |
| Gestion | - | 10.10.30.0 | 10.10.30.1 | 24 | - | - | lan | em7 | 10.10.30.100 | 10.10.30.200 | GESTION | - |
| WAN1 | - | 100.64.10.0 | 100.64.10.2 | 30 | GW_ISPA | 100.64.10.1 | wan | em2 | - | - | WAN1ISPA | SIERRANET_LOADBALANCE |
| WAN2 | - | 100.64.20.0 | 100.64.20.2 | 30 | GW_ISPB | 100.64.20.1 | wan2 | em3 | - | - | WAN2ISPB | SIERRANET_LOADBALANCE |
| WAN3 | - | 100.64.30.0 | 100.64.30.2 | 30 | GW_ISPC | 100.64.30.1 | wan3 | em4 | - | - | WAN3ISPC | SIERRANET_FAILOVER |

**`Descr`** es el nombre de la interfaz en pfSense: sin guion, guion bajo, punto
ni espacio en ningún caso (un separador aborta la carga de todas las reglas).
**`Grupo`** dice a qué grupo de gateway pertenece cada WAN; es la fuente del
balanceo, no el orden de las filas. Las VLAN y la gestión llevan `-`.
El grupo **por defecto** (el que pfSense usa para enrutar) se declara en §1 y
**no** se deduce del orden de esta tabla.

El tronco 802.1Q es **em8**. La gestión **no** es una VLAN: cuelga del puerto
dedicado `em7`, para que el NMS siga viendo el router si el switch cae.

## 3. Nodos

| Nombre | Tipo | vCPU | RAM MB | Adaptadores | MAC | Funcion |
|---|---|---|---|---|---|---|
| PFSENSE | qemu | 1 | 768 | 9 | 0c:12:23:9c:00:00 | NAT, firewall, VLAN, DHCP, limiters, multi-WAN, SNMP |
| ISP-A | qemu | 1 | 192 | 2 | 0c:6e:53:43:00:00 | Proveedor primario |
| ISP-B | qemu | 1 | 192 | 2 | 0c:c3:1b:f0:00:00 | Proveedor primario |
| ISP-C | qemu | 1 | 192 | 2 | 0c:c6:4a:6a:00:00 | Proveedor de respaldo |
| SW-CORE | ethernet_switch | - | - | 24 | - | Conmutacion L2, VLAN 10/20/40, tronco |
| SRV-NMS | qemu | 2 | 2048 | 1 | 0c:87:f8:a5:00:00 | Zabbix 7.0.32 |
| SRV-SERVICIOS | qemu | 2 | 1024 | 2 | 0c:09:98:09:00:00 | BIND9, nginx, SSH |
| C-R01..C-R10 | vpcs | - | 0 | 1 | - | Clientes residenciales |
| C-N01, C-N02 | vpcs | - | 0 | 1 | - | Clientes de negocio |
| NAT-OUT | cloud | - | - | 4 | - | Salida a la NIC Wi-Fi del host |
| MGMT-HOST | cloud | - | - | 2 | - | Acceso del host a SRV-SERVICIOS |

**Total: 21 nodos, 22 enlaces, 4416 MB de RAM configurada.**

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

## 10. Rangos reservados

Rangos que **no** pueden usarse para hosts del laboratorio. La verificación los
comprueba para impedir que una IP de un dispositivo caiga dentro.

| CIDR | Motivo |
|---|---|
| 0.0.0.0/8 | no enrutable |
| 10.0.2.0/24 | NAT interno de QEMU (eth de las VMs) |
| 10.102.56.0/22 | Wi-Fi del host Windows |
| 100.64.0.0/10 | CGNAT: solo en las WAN de los ISP, nunca en LAN |
| 127.0.0.0/8 | loopback |
| 169.254.0.0/16 | APIPA |
| 192.168.56.0/24 | VirtualBox Host-Only |
| 192.168.99.0/24 | VirtualBox Host-Only que GNS3 usa para MGMT-HOST |
| 224.0.0.0/4 | multicast |
| 240.0.0.0/4 | reservado |
