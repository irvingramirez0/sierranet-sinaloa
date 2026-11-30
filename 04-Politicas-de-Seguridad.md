# 04 — Políticas de Seguridad

> **Corrección (28-nov-2026).** Este documento describía cinco VLANs
> (10/20/30/40/50) aisladas. La auditoría comprobó que **no existía ninguna VLAN**:
> la segmentación era por `bridge0`/`bridge1` con 12 adaptadores en pfSense. Las
> políticas de abajo son correctas como **diseño** y se aplican sobre VLAN 802.1Q
> reales en la v2. La zona de gestión no es una VLAN sino un puerto dedicado
> (`em7`), y la 50 se sustituye por puertos de reserva en el switch.

## 1. Modelo de seguridad

SierraNet aplica un modelo de **defensa en profundidad** con cuatro capas: segmentación, control de acceso, protección de la administración y registro de eventos.

```
Capa 1 — Segmentación        VLAN 10/20/40 aisladas + zona de gestión (em7)
Capa 2 — Firewall/ACL        Reglas por zona en pfSense (block antes de pass)
Capa 3 — Administración      SSH solo desde la zona de gestión
Capa 4 — Auditoría           Logs de pfSense + Zabbix + bitácoras
```

## 2. Segmentación de red

| Zona | Subred | Acceso a Internet | Acceso a administración | Puerto |
|---|---|---|---|---|
| RESIDENCIAL (VLAN 10) | 10.10.10.0/24 | Sí | **No** (SSH bloqueado) | SW p1–p10 |
| NEGOCIOS (VLAN 20) | 10.10.20.0/24 | Sí | **No** (SSH bloqueado) | SW p11–p12 |
| GESTIÓN (`em7`) | 10.10.30.0/24 | Sí | **Sí** | directo a pfSense |
| SERVICIOS (VLAN 40) | 10.10.40.0/24 | Sí | Vía gestión | SW p13 |
| *reserva* | — | — | — | SW p14–p23 |

**Principio aplicado:** los clientes (residencial y negocios) nunca alcanzan el plano de administración; solo la zona de gestión puede administrar pfSense y los servidores.

**Implementación real** (`configs/pfsense/pfsense-v2.xml`, sección 7): dos reglas
`block` en las VLAN 10 y 20 con destino `10.10.30.0/24` puerto `tcp/22`, colocadas
**antes** de los `pass` porque pf evalúa arriba abajo y la primera coincidencia
gana. Sin `protocol => tcp` la regla se descarta silenciosamente.

## 3. Control de acceso (ACL)

### 3.1 Reglas de firewall

| # | Interfaz | Acción | Protocolo/Puerto | Destino | Justificación |
|---|---|---|---|---|---|
| 1 | vlan10 | **Block** | TCP/22 | 10.10.30.0/24 | Impide SSH desde los clientes residenciales |
| 2 | vlan20 | **Block** | TCP/22 | 10.10.30.0/24 | Impide SSH desde los clientes de negocio |
| 3-14 | vlan10, vlan20 | Pass | any | any + limiter | Salida de cada cliente con su tasa |
| 15 | vlan10 | Pass | any | any | Comodín de la zona residencial |
| 16 | vlan20 | Pass | any | any | Comodín de la zona de negocios |
| 17 | vlan40 | Pass | any | any | Servidores accesibles |
| 18 | lan (em7) | Pass | any | any | Administración desde el NMS |
| — | WAN1/2/3 | Block | all | — | Sin acceso entrante no solicitado (implícita) |

**Los dos bloqueos van primero a propósito.** Primera coincidencia gana: si un
`pass any` de la zona fuera antes, el bloqueo de SSH nunca se aplicaría.

### 3.2 Verificación de la ACL

```
Desde C-R01 (VLAN 10):  ssh 10.10.30.1   → RECHAZADO (log de pfSense)
Desde SRV-NMS (VLAN 30): ssh 10.10.30.1   → ACEPTADO
```

Evidencia: `Evidencias/capturas/pfsense/rules-check.png`

## 4. Protección de la administración

| Medida | Implementación |
|---|---|
| SSH restringido | Solo desde VLAN 30 |
| Contraseñas fuertes | Usuarios con contraseña de 10+ caracteres |
| Llave SSH | ED25519 para acceso automatizado |
| WebGUI | Solo en VLAN de gestión (y MGMT del host) |
| Sesiones | Timeout de inactividad en pfSense |

## 5. Autenticación

- **pfSense:** usuarios locales `admin` con contraseña.
- **Servidores:** usuario `sierra` con sudo y contraseña; llave SSH opcional.
- **Cloud-init:** contraseñas sembradas en el primer arranque y rotables.

## 6. Registro de eventos

| Fuente | Qué registra | Retención |
|---|---|---|
| pfSense Firewall Log | Conexiones bloqueadas/permitidas | 7 días |
| pfSense System Log | Eventos del sistema | 7 días |
| Zabbix | Alertas y cambios de estado | 30 días |
| Bitácoras manuales | Cambios y eventos relevantes | Indefinida |

## 7. Incidente de seguridad simulado (caso 10)

**Escenario:** un cliente de la VLAN 10 intenta conectarse por SSH a la administración de pfSense.

**Secuencia:**

1. El cliente ejecuta `ssh admin@10.10.30.1`.
2. pfSense evalúa la regla 2 (Block TCP/22) y **descarta** el paquete.
3. pfSense registra el intento en el firewall log con la IP de origen.
4. La alerta se eleva al NOC.
5. El operador verifica que el origen es un cliente legítimo (no intrusión) y documenta el incidente.
6. Se confirma que la política funciona y no requiere cambios.

**Tiempo de detección:** inmediato (log). **Tiempo de análisis:** < 15 min.

## 8. Medidas adicionales

- **Deshabilitar servicios innecesarios** en pfSense (no hay UPnP ni servicios expuestos en WAN).
- **Contraseña de root** de las VMs Alpine fijada en `sierra2026` (documentada para el equipo).
- **Respaldos cifrados** de las configuraciones.
- **Principio de mínimo privilegio** en los usuarios de los servidores.

## 9. Riesgos aceptados (laboratorio)

| Riesgo | Mitigación |
|---|---|
| Contraseñas documentadas en el repositorio | Solo para laboratorio académico; en producción usar gestor de secretos |
| Sin MFA | Fuera del alcance académico; documentado como mejora |
| Un solo host | Sin HA; respaldos y scripts de reconstrucción |
| Npcap/cloud no pasa tráfico del host | Limitación del entorno; no afecta la configuración de seguridad interna |

## 10. Evidencias

| Evidencia | Archivo |
|---|---|
| Reglas activas en pfSense | `Evidencias/capturas/pfsense/rules-check.png` |
| Asignación de interfaces | `Evidencias/capturas/pfsense/v2-applied3.png` |
| Bloqueo SSH documentado | `Evidencias/reportes/caso-10.txt` |
