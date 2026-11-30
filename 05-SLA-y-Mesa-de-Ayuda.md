# 05 — SLA y Mesa de Ayuda

## 1. Roles y responsabilidades

| Integrante | Rol | Responsabilidades clave |
|---|---|---|
| Irving Jesús Contreras Ramírez | Jefe de proyecto / Gerente de operaciones | SLA, escalamiento, políticas, coordinación |
| Kevin Vidaña Corral | Administrador de infraestructura y servicios | pfSense, VLANs, DHCP, NAT, servidores |
| Guillermo Eduardo Padilla Noriega | Administrador de monitoreo y alertas | Zabbix, umbrales y dashboards |
| Luis Eduardo Martínez Álvarez | Especialista en seguridad | Segmentación, ACL, incidentes |
| Kevin Alejandro García Inzunza | Soporte técnico / mesa de ayuda | Tickets, diagnóstico, clientes |
| Alex (apellido por confirmar) | Analista de métricas y reportes | Consumo, desempeño, informes FCAPS |

## 2. SLA interno

### 2.1 Compromisos de servicio

| Indicador | Compromiso | Medición |
|---|---|---|
| **Disponibilidad del servicio** | 99 % mensual | ICMP + HTTP check en Zabbix |
| **Respuesta a incidencias críticas** | ≤ 15 minutos | Timestamp ticket → primera acción |
| **Resolución de fallas críticas** | ≤ 2 horas | Timestamp ticket → cierre |
| **Interrupción por mantenimiento** | ≤ 4 horas/mes | Ventana programada |
| **Aviso de mantenimiento** | 48 horas antes | Notificación al canal |
| **Escalamiento** | 3 niveles | Ver §2.3 |

### 2.2 Cálculo de disponibilidad

```
Disponibilidad = (Tiempo total − Tiempo de indisponibilidad) / Tiempo total × 100
Objetivo: ≥ 99 %  → máximo ~7.2 h de indisponibilidad al mes
```

### 2.3 Escalamiento

| Nivel | Responsable | Tiempo de activación | Alcance |
|---|---|---|---|
| **N1** | Mesa de ayuda (Kevin Alejandro) | Inmediato | Diagnóstico inicial, reinicios, tickets |
| **N2** | Infraestructura (Kevin Vidaña) | 15 min sin solución | pfSense, VLANs, servidores |
| **N3** | Jefe de proyecto (Irving) | 1 h sin solución | Decisiones, proveedores, cambios mayores |

### 2.4 Clasificación de severidad

| Severidad | Definición | Respuesta | Resolución |
|---|---|---|---|
| Crítica | Servicio caído para todos los clientes | 15 min | 2 h |
| Alta | Un segmento caído o degradación > 50 % | 30 min | 4 h |
| Media | Un cliente afectado | 2 h | 24 h |
| Baja | Consulta o mejora | 1 día | 5 días |

## 3. Mesa de ayuda

### 3.1 Canales de atención

| Canal | Uso | Horario |
|---|---|---|
| Correo `soporte@sierranet.mx` | Tickets formales | 24/7 (respuesta en horario) |
| Teléfono | Emergencias | 8:00–20:00 |
| Portal (WordPress) | Autoservicio y estado | 24/7 |

### 3.2 Flujo de un ticket

```
1. Cliente reporta → 2. N1 registra (folio, severidad)
   → 3. Diagnóstico → 4. ¿Resuelto? 
        Sí → 5a. Registro y cierre
        No → 5b. Escala a N2 → ... → N3
   → 6. Documentar en bitácora
```

### 3.3 Formato de ticket

| Campo | Descripción |
|---|---|
| Folio | `TKT-YYYYMMDD-NNN` |
| Cliente | Código (C-R01, C-N01…) |
| Severidad | Crítica / Alta / Media / Baja |
| Descripción | Síntoma reportado |
| Diagnóstico | Causa identificada |
| Solución | Acción aplicada |
| Tiempo | Apertura → cierre |
| FCAPS | Función(es) involucrada(s) |

## 4. Inventario de equipos

### 4.1 Equipos de red

| Nombre | Tipo | SO / Plataforma | Red | Rol |
|---|---|---|---|---|
| PFSENSE | VM QEMU | pfSense CE 2.7.2 | 24 interfaces | Router perimetral |
| ISP-A | VM QEMU | Alpine 3.21 | 100.64.10.0/30 | Proveedor tier 1 |
| ISP-B | VM QEMU | Alpine 3.21 | 100.64.20.0/30 | Proveedor tier 1 |
| ISP-C | VM QEMU | Alpine 3.21 | 100.64.30.0/30 | Proveedor tier 2 (failover) |
| NAT-OUT | Nodo cloud | GNS3 | — | Salida del hipervisor |
| MGMT-HOST | Nodo cloud | GNS3 | 192.168.99.0/24 | Administración del host |

### 4.2 Servidores

| Nombre | SO | IP | Servicios |
|---|---|---|---|
| SRV-SERVICIOS | Ubuntu 24.04 | 10.10.40.10 | BIND9, WordPress, SSH, iperf3, Postfix, SNMP |
| SRV-NMS | Zabbix appliance 7.0.32 | 10.10.30.10 | Zabbix server y web |

### 4.3 Clientes

| Código | Tipo de nodo | Plan | IP reservada |
|---|---|---|---|
| C-R01 … C-R10 | VPCS | Hogar / HogarPlus / Comunidad | 10.10.10.101–110 |
| C-N01, C-N02 | Alpine | Negocio | 10.10.20.101–102 |

> El inventario completo actualizado está en `configs/clientes/reservas.csv`.

## 5. Bitácoras

### 5.1 Bitácora de eventos

Registra lo que ocurre: arranques, caídas, alertas, cambios de estado.

| Fecha | Hora | Evento | Impacto | Acción |
|---|---|---|---|---|
| 2026-11-26 | 13:17 | Servidor GNS3 reiniciado con rutas en D: | Ninguno | Verificado |
| 2026-11-26 | 14:00 | pfSense instalado desde ISO | Ninguno | UFS 100 GB |
| 2026-11-26 | 17:30 | VLANs 802.1Q aplicadas al kernel | Ninguno | em1.10, em1.30 activas |
| 2026-11-26 | 19:00 | Migración a interfaces directas (sin switch) | Reconfiguración | 14 interfaces activas |
| 2026-11-26 | 19:30 | ISPs con NAT operativos | Ninguno | Ping 0 % pérdida |

Archivo: `bitacoras/eventos.md`

### 5.2 Bitácora de cambios

| Fecha | Cambio | Solicitado por | Aprobado por | Resultado |
|---|---|---|---|---|
| 2026-11-26 | Cambio de consecuencias de la ruta MGMT | Kevin Vidaña | Irving | Aplicado |
| 2026-11-26 | Eliminación del switch SW-CORE y migración a interfaces directas | Kevin Vidaña | Irving | Aplicado y verificado |
| 2026-11-26 | Corrección de cloud-init (ens3, chpasswd) | Kevin Vidaña | Irving | Aplicado |

Archivo: `bitacoras/cambios.md`

## 6. Procedimiento de cambio

```
1. Solicitud       → describir el cambio, motivo y riesgo
2. Aprobación      → jefe de proyecto (Irving)
3. Ventana         → definir horario de baja
4. Respaldo        → config.xml antes del cambio
5. Ejecución       → aplicar el cambio
6. Verificación    → pruebas de aceptación
7. Registro        → bitácora de cambios
8. Rollback (si falla) → restaurar el respaldo
```

## 7. Política de respaldos

| Elemento | Frecuencia | Ubicación | Retención |
|---|---|---|---|
| pfSense `config.xml` | Tras cada cambio | `configs/pfsense/` | Permanente |
| `/etc` de servidores | Semanal | `configs/backups/` | 3 meses |
| `docker-compose.yml` | Tras cada cambio | `configs/servidores/` | Permanente |
| Configuraciones GNS3 | Tras cada cambio | `gns3/projects/` | Permanente |
| Repositorio Git | Push tras cada hito | Local | Permanente |

Procedimiento de restauración:

```bash
# pfSense
# Diagnostics → Backup & Restore → Upload config.xml
# o desde consola (opción 15 Restore recent configuration)

# Servidores
scp -i configs/ssh/sierranet_ed25519 configs/backups/<fecha>/etc sierra@10.10.40.10:/tmp/
```

## 8. Evidencias

| Evidencia | Archivo |
|---|---|
| Inventario | `configs/clientes/reservas.csv` |
| Bitácoras | `bitacoras/` |
| Respaldo de pfSense | `configs/pfsense/` |
| SLA en documento | este archivo |
