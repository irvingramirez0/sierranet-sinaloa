# 04 — Políticas de Seguridad

## 1. Modelo de seguridad

SierraNet aplica un modelo de **defensa en profundidad** con cuatro capas: segmentación, control de acceso, protección de la administración y registro de eventos.

```
Capa 1 — Segmentación        VLAN 10/20/30/40/50 aisladas
Capa 2 — Firewall/ACL        Reglas por interfaz en pfSense
Capa 3 — Administración      SSH solo desde VLAN 30
Capa 4 — Auditoría           Logs de pfSense + Zabbix + bitácoras
```

## 2. Segmentación de red

| Zona | Subred | Acceso a Internet | Acceso a administración |
|---|---|---|---|
| RESIDENCIAL (VLAN 10) | 10.10.10.0/24 | Sí (balanceado) | **No** (SSH bloqueado) |
| NEGOCIOS (VLAN 20) | 10.10.20.0/24 | Sí (balanceado) | **No** (SSH bloqueado) |
| GESTIÓN (VLAN 30) | 10.10.30.0/24 | Sí | **Sí** |
| SERVICIOS (VLAN 40) | 10.10.40.0/24 | Sí | Vía gestión |
| EXPANSIÓN (VLAN 50) | 10.10.50.0/24 | Reservado | — |

**Principio aplicado:** los clientes (residencial y negocios) nunca alcanzan el plano de administración; solo la VLAN de gestión puede administrar pfSense y los servidores.

## 3. Control de acceso (ACL)

### 3.1 Reglas de firewall

| # | Interfaz | Acción | Protocolo/Puerto | Destino | Justificación |
|---|---|---|---|---|---|
| 1 | opt3–opt14 | Pass | any | any (vía LOADBALANCE) | Salida de clientes |
| 2 | opt3–opt14 | **Block** | TCP/22 | any | Impide SSH desde clientes |
| 3 | lan (em7) | Pass | TCP/22 | any | Administración desde NOC |
| 4 | opt1 (em6) | Pass | any | any | Servidores accesibles |
| 5 | todas | Pass | DHCP/67 | — | Entrega de direcciones |
| 6 | WAN | Block | all | — | Sin acceso entrante no solicitado |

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
