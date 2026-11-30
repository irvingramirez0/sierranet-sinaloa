# 00 — Introducción

**Proyecto Integrador:** Diseño y operación de un ISP local con monitoreo, seguridad y administración de red
**Empresa:** SierraNet Sinaloa
**Institución:** Tecnológico Nacional de México — Campus Instituto Tecnológico de Culiacán
**Materia:** PVC-AdR-2026 · Administración de Redes
**Fecha de entrega:** 30 de noviembre de 2026

---

## 1. Descripción del proyecto

SierraNet Sinaloa es una empresa proveedora de servicios de Internet (ISP) orientada a una comunidad rural de Sinaloa y sus comunidades vecinas. El presente proyecto diseña, implementa y documenta su infraestructura técnica y operativa, aplicando las cinco funciones de administración de redes **FCAPS** (Fault, Configuration, Accounting, Performance y Security) de forma integrada.

La solución se materializa en un laboratorio funcional sobre **GNS3 2.2.61** con aceleración por hardware **QEMU 11.1 + WHPX**, que reproduce fielmente una operación de ISP: tres proveedores de Internet con balanceo y failover, segmentación por VLAN, servicios de red esenciales, monitoreo centralizado (NOC) y procedimientos operativos con SLA.

## 2. Objetivo general

Diseñar e implementar un modelo operativo de ISP que permita ofrecer conectividad a clientes residenciales y pequeños negocios, integrando servicios de red, monitoreo, soporte técnico, seguridad, medición de consumo y administración de la infraestructura, con un enfoque académico y práctico.

## 3. Objetivos específicos

1. Diseñar una topología de red segmentada en zonas (residencial, negocios, gestión, servicios y expansión).
2. Implementar servicios esenciales: DHCP, DNS, HTTP/HTTPS, NAT, firewall, SSH y control de ancho de banda.
3. Integrar tres proveedores de Internet con balanceo de carga (dos enlaces) y failover automático (tercero).
4. Desplegar un NOC con estado general, mapa de red y métricas operativas.
5. Aplicar FCAPS mediante casos simulados con evidencias y tiempos de recuperación medidos.
6. Documentar la operación: inventario, bitácoras, respaldos, SLA y mesa de ayuda.

## 4. Alcance

### 4.1 Incluido

| Componente | Implementación |
|---|---|
| Router perimetral | pfSense CE 2.7.2 (VM QEMU) — NAT, firewall con estado, multi-WAN, VLANs 802.1Q, DHCP, 4 limiters dummynet, SNMP |
| Proveedores | 3 routers ISP (Alpine Linux) con NAT hacia la salida del host |
| Segmentación | 3 VLAN 802.1Q reales sobre un tronco único (`em8`) más una LAN de gestión en puerto dedicado (`em7`) |
| Conmutación | SW-CORE, switch L2 de GNS3 de 24 puertos: p0 tronco, p1-p10 VLAN 10, p11-p12 VLAN 20, p13 VLAN 40 |
| Clientes | 12 clientes VPCS: 10 residenciales y 2 de negocio |
| Servidores | SRV-SERVICIOS (BIND9, nginx, SSH, iperf3) y SRV-NMS (Zabbix 7.0.32) |
| Monitoreo | Zabbix 7 con 10 hosts y 9 triggers; NOC propio con 3 vistas |
| Operación | Inventario, bitácoras, respaldos, SLA 99 %, mesa de ayuda |

### 4.2 Fuera de alcance

- Operación comercial real (facturación, contratos con clientes).
- Enlaces de fibra óptica física y equipos OLT/ONT reales (simulados sobre el troncal).
- Proxy/caché (opcional en el PDF): se documenta la justificación técnica de su omisión.
- Alta disponibilidad del hipervisor (laboratorio académico sobre una sola máquina).

## 5. Equipo y roles

| Integrante | Rol | Responsabilidades |
|---|---|---|
| Irving Jesús Contreras Ramírez | Jefe de proyecto / gerente de operaciones | Coordinación, SLA, definición de políticas y escalamiento |
| Kevin Vidaña Corral | Administrador de infraestructura y servicios | pfSense, VLANs, DHCP, NAT, servidores |
| Guillermo Eduardo Padilla Noriega | Administrador de monitoreo y alertas | Zabbix, umbrales y dashboards |
| Luis Eduardo Martínez Álvarez | Especialista en seguridad y control de acceso | Segmentación, ACL, hardening, incidentes de seguridad |
| Kevin Alejandro García Inzunza | Especialista en soporte técnico y mesa de ayuda | Tickets, diagnóstico, atención a clientes |
| Alex (apellido por confirmar) | Analista de métricas y reportes | Consumo, desempeño, informes FCAPS |

## 6. Entorno técnico

| Recurso | Especificación |
|---|---|
| Hipervisor | Windows 11 (WSL/QEMU), GNS3 2.2.61, QEMU 11.1.0 con WHPX |
| Host | ASUS TUF F15, Intel i5-12500H (12C/16T), 16 GB RAM, SSD 519 GB libres |
| Ruta del proyecto | `D:\SierraNet-ISP` |
| Control de versiones | Git local con commits por hito |
| Documentación | Markdown (este paquete) + presentación Marp |

## 7. Resumen de la solución

```
   ISP-A (balanceo)   ISP-B (balanceo)   ISP-C (failover)
   100.64.10.0/30     100.64.20.0/30     100.64.30.0/30
         \                 |                  /
          \________________|_________________/
                           |
                 ┌──────────────────────┐
                 │   pfSense CE 2.7.2   │
                 │ NAT · Firewall · LB  │
                 │ 24 interfaces        │
                 └──────────┬───────────┘
                            │
     ┌──────────┬───────────┼───────────┬──────────────┐
     │          │           │           │              │
  VLAN 10    VLAN 20     VLAN 30     VLAN 40       VLAN 50
 RESIDENCIAL NEGOCIOS    GESTIÓN    SERVICIOS     EXPANSIÓN
 10.10.10/24 10.10.20/24 10.10.30/24 10.10.40/24  10.10.50/24
 10 clientes 2 clientes   SRV-NMS     SRV-SERVICIOS (reservada)
```

## 8. Estructura de la documentación

| Documento | Contenido |
|---|---|
| `00-Introduccion.md` | Este documento |
| `01-Topologia-y-Arquitectura.md` | Topología, direccionamiento, VLANs, justificación |
| `02-Servicios-Implementados.md` | DHCP, DNS, HTTP, NAT, firewall, SSH, SNMP y pruebas |
| `03-Monitoreo-y-FCAPS.md` | NOC, métricas, alertas y evidencias FCAPS |
| `04-Politicas-de-Seguridad.md` | Segmentación, ACL, control de acceso e incidentes |
| `05-SLA-y-Mesa-de-Ayuda.md` | Roles, SLA, mesa de ayuda, respaldos, inventario |
| `06-Registro-de-Incidencias.md` | Los 11 casos FCAPS con diagnóstico y tiempos |
| `07-Resumen-Final.md` | Resultados, retos, conclusiones |
| `Evidencias/` | 120+ capturas, reportes y configuraciones |
| `presentacion/` | Presentación final (Marp) |

## 9. Repositorio y reproducibilidad

Todo el proyecto vive en `D:\SierraNet-ISP`:

```
D:\SierraNet-ISP\
├── 00-Introduccion.md … 07-Resumen-Final.md
├── Evidencias\{capturas,reportes,dashboards,diagramas}
├── configs\{pfsense,cloudinit,switch,isp,servidores,clientes}
├── scripts\          (build_topology.py, tandas.py, seed_iso.py, …)
├── gns3\             (proyecto e imágenes)
├── docs\             (guías de instalación y configuración)
└── presentacion\     (Marp)
```

La reconstrucción completa del laboratorio está documentada en `docs/guia-topologia-gns3.md` y automatizada en `scripts/build_topology.py`.
