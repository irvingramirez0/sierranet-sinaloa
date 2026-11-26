# Especificación de diseño — SierraNet Sinaloa
## Proyecto Integrador: Diseño y operación de un ISP local con monitoreo, seguridad y administración de red

**Institución:** Tecnológico Nacional de México — Campus Instituto Tecnológico de Culiacán
**Materia:** PVC-AdR-2026 / Administración de Redes
**Entrega:** lunes 30 de noviembre de 2026, 00:00
**Fecha de especificación:** 26 de noviembre de 2026
**Ruta del proyecto:** `D:\SierraNet-ISP`

---

## 1. Contexto y objetivo

Diseñar, implementar y documentar la infraestructura técnica y operativa de **SierraNet Sinaloa**, un ISP para una comunidad rural y comunidades vecinas, aplicando las funciones FCAPS (Fault, Configuration, Accounting, Performance, Security) de forma integrada, con un NOC de al menos tres vistas y un paquete documental de 8 archivos más presentación final.

Toda decisión de esta especificación fue aprobada explícitamente por el equipo mediante consulta directa. No hay supuestos sin validar.

## 2. Equipo y roles

| Integrante | Rol |
|---|---|
| Irving Jesús Contreras Ramírez | Jefe de proyecto / gerente de operaciones |
| Kevin Vidaña Corral | Administrador de infraestructura y servicios |
| Guillermo Eduardo Padilla Noriega | Administrador de monitoreo y alertas |
| Luis Eduardo Martínez Álvarez | Especialista en seguridad y control de acceso |
| Kevin Alejandro García Inzunza | Especialista en soporte técnico y mesa de ayuda |
| Alex (apellido pendiente) | Analista de métricas y reportes |

## 3. Arquitectura de red

### 3.1 Planos y segmentación

Cinco VLANs sobre un troncal 802.1Q entre pfSense y un switch Linux VLAN-aware:

| VLAN | Nombre | Subred | Gateway | Propósito |
|---|---|---|---|---|
| 10 | RESIDENCIAL | 10.10.10.0/24 | 10.10.10.1 | 10 clientes VPCS (Hogar / Hogar Plus) |
| 20 | NEGOCIOS | 10.10.20.0/24 | 10.10.20.1 | 2 clientes Alpine (Negocio) |
| 30 | GESTIÓN | 10.10.30.0/24 | 10.10.30.1 | Servidor de monitoreo (NMS), administración SSH |
| 40 | SERVICIOS | 10.10.40.0/24 | 10.10.40.1 | Servidor de servicios (DNS, HTTP, correo, iperf3) |
| 50 | EXPANSIÓN | 10.10.50.0/24 | 10.10.50.1 | Reservada para comunidades vecinas (documentada) |

### 3.2 WANs y proveedores

| WAN | Proveedor | Subred de enlace | Rol |
|---|---|---|---|
| WAN1 | ISP-A (Alpine VM) | 100.64.10.0/30 | Balanceo — tier 1 |
| WAN2 | ISP-B (Alpine VM) | 100.64.20.0/30 | Balanceo — tier 1 |
| WAN3 | ISP-C (Alpine VM) | 100.64.30.0/30 | Respaldo / failover — tier 2 |

- pfSense: Gateway Groups con *Failover* entre tier 1 y tier 2; balanceo por política entre ISP-A e ISP-B.
- Cada router ISP es una VM Alpine Linux con NAT hacia salida del host (GNS3 cloud/NAT).

### 3.3 Dispositivos del laboratorio (GNS3 2.2.61)

| Componente | Tecnología | Recursos aprox. |
|---|---|---|
| Router perimetral | pfSense CE 2.7.2 qcow2 | 1 GB RAM |
| Routers ISP ×3 | Alpine virt qcow2 | 3 × 256 MB |
| Switch distribución | Alpine virt qcow2 con `vlan_filtering` | 256 MB |
| Servidor de servicios | Ubuntu 24.04 cloud image | 3 GB RAM |
| Servidor de monitoreo | Ubuntu 24.04 cloud image | 4 GB RAM |
| Clientes | 10 VPCS + 2 Alpine | ~192 MB |

Arranque por tandas para no exceder ~8.5 GB de RAM pico. Hipervisor: QEMU local de GNS3 con aceleración WHPX.

### 3.4 Servicios

| Servicio | Ubicación | Detalle |
|---|---|---|
| DHCP | pfSense | Reservas estáticas por cliente, lease por VLAN |
| DNS | Servidor servicios (BIND9) | Zonas directa `sierranet.mx` e inversa; forwarders 8.8.8.8 / 1.1.1.1 |
| HTTP/HTTPS | Servidor servicios (Docker) | WordPress + MySQL + nginx como sitio corporativo |
| SSH | pfSense y servidores | Solo accesible desde VLAN 30 (regla explícita) |
| iperf3 | Servidor servicios + clientes Alpine | Pruebas de ancho de banda y limiters |
| SNMP v2c | pfSense, switch, servidores, ISPs | Métricas para Zabbix |
| Correo de alertas | Postfix en servidor servicios | SMTP local, entrega a buzón del NOC |
| Proxy/caché | **No implementado** | Opcional en el PDF; justificación técnica en doc 02 |

### 3.5 Control de ancho de banda

Limiters de pfSense por IP/cliente:

| Plan | Descarga | Subida |
|---|---|---|
| Hogar | 10 Mbps | 10 Mbps |
| Hogar Plus | 20 Mbps | 5 Mbps |
| Negocio | 30 Mbps | 10 Mbps |
| Comunidad | 5 Mbps | 2 Mbps |

## 4. Monitoreo y NOC

- **VM Monitoreo (VLAN 30)**, Docker Compose: Zabbix 7 (server + web + agente), Grafana (datasource Zabbix), ntopng (espejo de puerto del switch).
- **Tres vistas obligatorias**:
  1. *Estado general*: disponibilidad de enlaces WAN, servicios activos, estado de dispositivos, alertas vigentes.
  2. *Mapa/topología*: mapa de red en Zabbix + diagrama draw.io con VLANs, clientes y enlaces de respaldo.
  3. *Alertas y métricas*: uso de ancho de banda, clientes con consumo elevado, fallas de servicio, tiempos de recuperación.
- **Umbrales**: enlace down 60 s; latencia > 80 ms durante 5 min; pérdida > 3 %; CPU > 85 % durante 10 min; utilización WAN > 85 % durante 10 min; HTTP 5xx o DNS fallido.
- **Notificación**: Action de Zabbix → correo SMTP local (Postfix). Sin integraciones externas.

## 5. FCAPS — casos simulados

Once casos (10 del PDF + 1 integrador):

1. Caída de enlace ISP-A → failover a ISP-C (F, P, A)
2. Pérdida de conectividad de un cliente (F, C)
3. Falla de dispositivo: switch apagado (F, P)
4. Degradación de servicio DNS/HTTP (F, P)
5. Saturación de ancho de banda con iperf3 (A, P)
6. Cliente con consumo elevado (A, S)
7. Cambio planificado: nuevo limiter / ajuste VLAN (C)
8. Recuperación de configuración desde respaldo (C, F)
9. Falla de ISP-B con ISP-A caído (F, A, P)
10. Incidente de seguridad: intento de SSH no autorizado (S, F)
11. **Caso integrador**: caída de ISP-A + alerta por correo + ticket + métricas + restauración (F, C, A, P, S)

Cada caso se registra en `06-Registro-de-Incidencias.md` con: caso, diagnóstico, evidencias, solución, tiempo de recuperación y funciones FCAPS involucradas.

## 5.1 Presentación final y evidencias

- **Presentación final**: participan los **6 integrantes**. Duración objetivo **20+ minutos** (20–25 diapositivas en Marp, exportable a PDF/PPTX), con secciones: descripción, arquitectura, demostración en vivo, incidentes, resultados, retos y soluciones.
- **Evidencias**: generación **automática + manual**:
  - Automáticas: capturas de consolas GNS3 (CLI de equipos), GUI web (pfSense, Zabbix, Grafana, WordPress) con navegador headless, y salidas de comandos (`ping`, `dig`, `iperf3`, `snmpwalk`) guardadas en `Evidencias/`.
  - Manuales: checklist exacto de capturas de pantalla que el equipo toma durante la demo.
  - Toda evidencia se marca con fecha, dispositivo y caso FCAPS asociado.

## 6. Operación y SLA

- **SLA interno**: disponibilidad 99 % mensual; respuesta a incidencias críticas ≤ 15 min; resolución de fallas críticas ≤ 2 h; mantenimiento ≤ 4 h/mes con aviso de 48 h; escalamiento en 3 niveles (N1 mesa de ayuda → N2 infraestructura → N3 jefe de proyecto).
- **Gestión de configuración**: inventario en Markdown, bitácoras de eventos y cambios, respaldos (`config.xml` de pfSense, `/etc` de servidores, `docker-compose.yml`), git local con commits por hito, procedimiento de cambio y recuperación.
- **Mesas de ayuda**: registro de tickets con folio, severidad, diagnóstico y solución.

## 7. Estructura de entregables

```
D:\SierraNet-ISP\
├── README.md
├── 00-Introduccion.md … 07-Resumen-Final.md   (en raíz, según PDF §14)
├── Evidencias/{capturas,diagramas,reportes,dashboards}/
├── configs/            (pfSense, switch, ISPs, servidores, docker-compose)
├── scripts/            (API GNS3, pruebas de aceptación, respaldos)
├── gns3/               (proyecto y plantillas)
├── bitacoras/          (eventos, cambios, tickets)
├── presentacion/       (Marp → PDF/PPTX)
└── docs/superpowers/specs/  (esta especificación)
```

## 8. Plan de ejecución (orden aprobado: implementación primero)

1. Preparación del entorno: carpetas, git, descarga de imágenes, plantillas GNS3.
2. Construcción de topología vía API de GNS3 + guía manual de respaldo.
3. Configuración: pfSense, switch 802.1Q, routers ISP, servidores.
4. Verificación por servicio (checklist).
5. Monitoreo: hosts Zabbix, triggers, actions de correo, dashboards Grafana, ntopng.
6. Ejecución de los 11 casos FCAPS con captura de evidencias.
7. Redacción de los 8 documentos + diagramas + presentación Marp.
8. Cierre operativo: inventario, bitácoras, SLA, respaldos, commit final.

## 9. Criterios de aceptación

- 12 clientes con IP asignada por DHCP (reservas) y conectividad verificada.
- Navegación HTTP/HTTPS y resolución DNS desde VLAN 10 y 20.
- Balanceo visible en 2 WAN; failover medido < 60 s.
- Limiters verificados con iperf3 (antes/después).
- Alerta de correo recibida ante caída simulada.
- SSH bloqueado desde VLAN 10 y permitido desde VLAN 30.
- NOC con las 3 vistas y datos reales del laboratorio.
- 11 casos FCAPS documentados con capturas y tiempos de recuperación.
- 8 documentos y presentación final completos en la estructura del PDF §14.

## 10. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| RAM limitada (16 GB) | Arranque por tandas (~8.5 GB pico); priorizar capturas por bloque |
| Consolas QEMU/WHPX inestables | Guía manual de reconstrucción; respaldos de config |
| Tiempo restante (~3 días) | Orden implementación primero + documentos al cierre de cada bloque de evidencias |
| Imágenes no descargadas | Scripts de descarga verificada con checksums |
| Dependencia de Internet para descargas | Mirrors alternos documentados |
