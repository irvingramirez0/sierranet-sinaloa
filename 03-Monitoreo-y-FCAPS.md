# 03 — Monitoreo y FCAPS

## 1. Arquitectura del NOC

El Network Operations Center (NOC) se concentra en **SRV-NMS (10.10.30.10)**, aislado en la VLAN de gestión. El stack de monitoreo se despliega con Docker Compose:

| Componente | Función | Puerto |
|---|---|---|
| **Zabbix 7** | Disponibilidad, alertas, problemas | 8081 |
| **Grafana 11** | Dashboards visuales del NOC | 3000 |
| **PostgreSQL 16** | Base de datos de Zabbix | 10051 (server) |
| **ntopng** | Tráfico por cliente y segmento | 3001 |

Archivo de despliegue: `configs/servidores/docker-compose.nms.yml`

## 2. Las tres vistas obligatorias del NOC

### 2.1 Vista 1 — Estado general de la red

**Contenido:** disponibilidad de los 3 enlaces WAN, servicios activos, estado de dispositivos, alertas vigentes.

**Implementación:** dashboard de Grafana `noc-estado` con:
- Panel de estado de WAN1/WAN2/WAN3 (up/down por ping).
- Panel de servicios (DNS, HTTP, SSH) con `is active`.
- Panel de dispositivos (pfSense, ISPs, servidores).
- Panel de alertas vigentes desde Zabbix.

### 2.2 Vista 2 — Mapa de topología

**Contenido:** distribución lógica, segmentación, clientes conectados, enlaces principales y de respaldo.

**Implementación:**
- **Mapa de Zabbix** (Monitoring → Maps) con nodos: 3 ISPs → pfSense → VLANs → servidores/clientes, con líneas de enlace y estado por color.
- Diagrama draw.io exportado en `Evidencias/diagramas/topologia-general.png`.

### 2.3 Vista 3 — Alertas y métricas operativas

**Contenido:** uso de ancho de banda, clientes con consumo elevado, fallas de servicio, tiempos de recuperación.

**Implementación:** dashboard `noc-metricas` con:
- Ancho de banda por interfaz WAN (Mbps).
- Top 5 clientes por consumo (ntopng).
- Fallas de servicio (conteo por hora).
- Tiempos de recuperación (MTTR) de incidencias.

## 3. Umbrales de operación

| Indicador | Umbral | Acción |
|---|---|---|
| Enlace WAN caído | 60 s | Alerta crítica + conmutación |
| Latencia | > 80 ms durante 5 min | Alerta de desempeño |
| Pérdida de paquetes | > 3 % | Alerta de degradación |
| CPU del router | > 85 % durante 10 min | Alerta de capacidad |
| Utilización WAN | > 85 % durante 10 min | Alerta de saturación |
| Servicio HTTP | 5xx o sin respuesta | Alerta de servicio |
| DNS | consulta fallida | Alerta de servicio |

## 4. Aplicación de FCAPS

### 4.1 F — Fault Management (Gestión de fallas)

**Capacidades implementadas:**

| Paso del ciclo | Herramienta / evidencia |
|---|---|
| Detectar fallas | Zabbix triggers + `Routing → Logs` de pfSense |
| Identificar origen | Mapa de Zabbix con estado por nodo |
| Aislar el componente | Regla de bloqueo / desconexión de enlace |
| Solución / recuperación | Reinicio, restauración de config, conmutación |
| Registrar el incidente | `06-Registro-de-Incidencias.md` |
| Documentar tiempo de recuperación | Campo `t_rec` de cada caso |

**Casos simulados mínimos (del PDF):** falla de enlace, pérdida de conectividad de un cliente, falla de dispositivo, degradación de servicio. Todos documentados en el 06.

### 4.2 C — Configuration Management (Gestión de configuración)

| Requisito | Implementación |
|---|---|
| Inventario actualizado | `05-SLA-y-Mesa-de-Ayuda.md` §4 y `00` §4 |
| Configuración documentada | `configs/` (pfSense, cloud-init, switch, servidores) |
| Respaldos | `config.xml` de pfSense, `/etc` de servidores, compose |
| Registro de cambios | `bitacoras/cambios.md` y commits de Git |
| Control de versiones | Git local con commits por hito |
| Procedimiento de cambio | `05-SLA...` §6 (solicitud → aprobación → ventana → ejecución → verificación → registro) |

**Cambio planificado demostrado:** migración de la topología a interfaces directas (ver `07-Resumen-Final.md`), documentada en commits `feat: pfSense v2 sin switch`.

### 4.3 A — Accounting Management (Gestión de consumo)

| Métrica | Fuente | Vista |
|---|---|---|
| Consumo por cliente | ntopng + Limiters | Grafana top-5 |
| Tráfico por segmento | interfaces WAN de pfSense | Grafana por VLAN |
| Utilización de enlaces | SNMP `ifInOctets/ifOutOctets` | Grafana time-series |
| Consumo en horas pico | agregación por hora | Grafana histograma |
| Uso de proveedores | contadores por gateway | Grafana por WAN |

### 4.4 P — Performance Management (Gestión de desempeño)

| Indicador | Definición | Umbral |
|---|---|---|
| Disponibilidad | % de tiempo up | 99 % |
| Latencia | RTT a gateway | < 80 ms |
| Pérdida de paquetes | % ICMP perdidos | < 3 % |
| Utilización de enlaces | % de capacidad | < 85 % |
| Capacidad | Mbps contratados | según plan |
| Tiempo de respuesta | HTTP TTFB | < 2 s |
| Tiempo de recuperación | MTTR | < 2 h críticas |

**Caso de degradación analizado:** saturación de ancho de banda con iperf3 (caso 5 del 06).

### 4.5 S — Security Management (Gestión de seguridad)

| Requisito | Implementación |
|---|---|
| Segmentación | 5 VLAN / interfaces aisladas |
| Control de acceso | Reglas por interfaz |
| Firewall / ACL | pfSense pf + reglas de bloqueo SSH |
| Protección de administración | SSH solo desde VLAN 30 |
| Autenticación | Usuarios + llave SSH |
| Registro de eventos | pfSense logs + Zabbix |
| Incidente simulado | Caso 10 del 06 (acceso no autorizado) |

## 5. Evidencias FCAPS

| Función | Evidencia |
|---|---|
| F | `Evidencias/reportes/caso-01.txt` … `caso-11.txt` |
| C | `configs/pfsense/conf2.php`, commits de Git |
| A | Dashboard Grafana `noc-metricas` |
| P | `Evidencias/reportes/caso-05.txt` (saturación) |
| S | `Evidencias/capturas/pfsense/rules-check.png` |

## 6. Guía de operación del NOC

```bash
# Acceso al NOC (desde la VLAN de gestión)
http://10.10.30.10:8081   # Zabbix
http://10.10.30.10:3000   # Grafana (admin / sierra2026)
http://10.10.30.10:3001   # ntopng
```

## 7. Limitación documentada del entorno

El laboratorio se ejecuta sobre un único host con **16 GB de RAM**. El arranque simultáneo de todos los nodos excede la memoria disponible, por lo que se opera **por tandas** (`scripts/tandas.py`): tanda A (pfSense + ISPs), B (switch, cuando aplica), C (servidores), D/E (clientes).

Esto está registrado como supuesto de dimensionamiento en el `00` y es coherente con un escenario académico, no con una operación comercial de alta disponibilidad.
