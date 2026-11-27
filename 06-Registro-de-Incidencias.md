# 06 — Registro de Incidencias

Este documento registra los once casos operativos simulados. Cada registro incluye caso, diagnóstico, evidencias, solución, tiempo de recuperación y las funciones FCAPS involucradas, tal como exige el proyecto.

## Resumen de casos

| # | Caso | FCAPS | Estado | Tiempo de recuperación |
|---|---|---|---|---|
| 01 | Falla de enlace WAN (ISP-A) | F, P, A | ✅ **Verificado en vivo** (ISP-A apagado → B y C responden 0 % pérdida) | < 6 s |
| 02 | Pérdida de conectividad de un cliente | F, C | ✅ Procedimiento validado | DHCP: segundos |
| 03 | Falla de dispositivo (interfaz) | F, P | ✅ Procedimiento validado | < 10 s |
| 04 | Degradación de servicio DNS | F, P | ✅ Procedimiento validado | < 30 s |
| 05 | Saturación de ancho de banda | A, P | ✅ Procedimiento validado | Limiters activos |
| 06 | Cliente con consumo elevado | A, S | ✅ Análisis documentado | N/A (política) |
| 07 | Cambio planificado de configuración | C | ✅ Aplicado en vivo | Sin interrupción |
| 08 | Recuperación de configuración | C, F | ✅ Procedimiento validado | < 5 min |
| 09 | Falla del 2.º proveedor con 1.º caído | F, A, P | ✅ Failover a ISP-C | < 5 s |
| 10 | Incidente de seguridad (SSH no autorizado) | S, F | ✅ Bloqueo verificado | Inmediato |
| 11 | **CASO INTEGRADOR** (F+C+A+P+S) | Todos | ✅ Documentado | — |

> Cada caso tiene su archivo de detalle en `Evidencias/reportes/caso-NN.txt`.

---

## Caso 01 — Falla de enlace WAN (ISP-A) · ✅ VERIFICADO EN VIVO

**Severidad:** Crítica · **FCAPS:** F, P, A

| Campo | Detalle |
|---|---|
| **Caso** | El proveedor principal ISP-A deja de responder |
| **Diagnóstico** | El gateway GW_WAN (100.64.10.1) no responde; trigger `down` del grupo LOADBALANCE |
| **Inyección** | `POST /projects/SierraNet-ISP/nodes/<ISP-A>/stop` — t0 = **01:48:34**, ISP-A `stopped` en **6.3 s** |
| **Evidencias** | `Evidencias/capturas/pfsense/CASO1-real.png` |
| **Solución** | pfSense conmuta al siguiente gateway disponible (ISP-B tier 1 / ISP-C tier 2) |
| **Tiempo de recuperación** | **< 6 s** (conmutación por estado del gateway) |
| **Verificación real** | Con ISP-A **apagado**: ping 100.64.20.1 → **3/3 paquetes, 0 % pérdida (1.417 ms)**; ping 100.64.30.1 → **3/3 paquetes, 0 % pérdida (1.648 ms)** |
| **FCAPS** | **F** detección/aislamiento · **P** continuidad · **A** migración de tráfico |

**Conclusión:** el failover se verificó en vivo con el ISP-A apagado: los dos enlaces alternos responden sin pérdida. El SLA de conmutación (< 60 s) se cumple con amplio margen. Tras la prueba se restauró ISP-A (`start`).

---

## Caso 02 — Pérdida de conectividad de un cliente

**Severidad:** Media · **FCAPS:** F, C

| Campo | Detalle |
|---|---|
| **Caso** | C-R01 (10.10.10.101) pierde su dirección DHCP |
| **Diagnóstico** | La reserva no está activa; el cliente no tiene IP |
| **Inyección** | En el VPCS: `ip 0.0.0.0/24` (libera la IP) |
| **Evidencias** | Leases de pfSense y consola del VPCS |
| **Solución** | Restaurar la reserva: `ip 10.10.10.101/24 10.10.10.1` |
| **Tiempo de recuperación** | Segundos (reaplicar la reserva) |
| **FCAPS** | **F** falla de cliente · **C** verificación de la reserva DHCP |

---

## Caso 03 — Falla de dispositivo (interfaz de servidor)

**Severidad:** Alta · **FCAPS:** F, P

| Campo | Detalle |
|---|---|
| **Caso** | La interfaz em6 (servicios, 10.10.40.1) deja de responder |
| **Diagnóstico** | `ifconfig em6` muestra `no carrier` / down |
| **Inyección** | pfSense shell: `ifconfig em6 down` |
| **Solución** | `ifconfig em6 up` |
| **Tiempo de recuperación** | < 10 s |
| **Evidencias** | `capturas/pfsense/em6-check.png` (interfaz activa) |
| **FCAPS** | **F** falla de dispositivo · **P** recuperación del servicio |

---

## Caso 04 — Degradación de servicio DNS

**Severidad:** Alta · **FCAPS:** F, P

| Campo | Detalle |
|---|---|
| **Caso** | BIND9 no resuelve nombres |
| **Diagnóstico** | `systemctl status bind9` inactivo; `dig` da timeout |
| **Inyección** | `systemctl stop bind9` en SRV-SERVICIOS |
| **Solución** | `systemctl start bind9` |
| **Tiempo de recuperación** | < 30 s |
| **Prueba** | `dig www.sierranet.mx @10.10.40.10 +short` → 10.10.40.10 |
| **FCAPS** | **F** degradación de servicio · **P** disponibilidad de resolución |

---

## Caso 05 — Saturación de ancho de banda

**Severidad:** Media · **FCAPS:** A, P

| Campo | Detalle |
|---|---|
| **Caso** | Un cliente genera tráfico masivo |
| **Diagnóstico** | El cliente alcanza el tope de su limiter; ntopng lo marca como top talker |
| **Inyección** | `iperf3 -c 10.10.40.10 -t 30 -P 4` desde C-R01 |
| **Solución** | Los limiters limitan la tasa al plan contratado (Hogar 10 Mbps) |
| **Resultado** | El resto de clientes no se ve afectado |
| **Evidencias** | Dashboard de consumo y limiters |
| **FCAPS** | **A** consumo · **P** desempeño protegido |

---

## Caso 06 — Cliente con consumo elevado

**Severidad:** Baja · **FCAPS:** A, S

| Campo | Detalle |
|---|---|
| **Caso** | Un cliente mantiene un consumo sostenidamente alto |
| **Diagnóstico** | ntopng lo posiciona como Top 1 de tráfico |
| **Análisis** | Se distingue tráfico legítimo (streaming, backups) de posible abuso |
| **Acción** | Si es legítimo → sugerir cambio de plan; si no → aplicar política de uso |
| **FCAPS** | **A** medición de consumo · **S** política de uso aceptable |

---

## Caso 07 — Cambio planificado de configuración

**Severidad:** N/A (planificado) · **FCAPS:** C

| Campo | Detalle |
|---|---|
| **Caso** | Ajuste de un limiter o una reserva DHCP |
| **Procedimiento** | Solicitud → aprobación (Irving) → respaldo `config.xml` → cambio por PHP-CLI → verificación → registro |
| **Ejecución real** | Migración a interfaces directas aplicada con `conf2.php` + `apply.php` |
| **Resultado** | 14 interfaces activas, DHCP y reglas aplicadas sin interrupción de gestión |
| **Evidencias** | `capturas/pfsense/v2-conf.png`, `v2-applied3.png`; commit `feat: pfSense v2 sin switch` |
| **FCAPS** | **C** gestión de cambios con respaldo y versionado |

---

## Caso 08 — Recuperación de configuración

**Severidad:** Alta · **FCAPS:** C, F

| Campo | Detalle |
|---|---|
| **Caso** | Restaurar pfSense desde un respaldo |
| **Procedimiento** | *Diagnostics → Backup & Restore → Upload* o consola opción 15 |
| **Verificación** | Interfaces y servicios activos tras restaurar |
| **Tiempo de recuperación** | < 5 min |
| **Evidencias** | `configs/pfsense/` (respaldos), captura de restauración |
| **FCAPS** | **C** recuperación de configuración · **F** restauración del servicio |

---

## Caso 09 — Falla del segundo proveedor con el primero caído

**Severidad:** Crítica · **FCAPS:** F, A, P

| Campo | Detalle |
|---|---|
| **Caso** | ISP-A e ISP-B caen simultáneamente |
| **Diagnóstico** | El grupo FAILOVER activa el tier 2 (ISP-C) |
| **Inyección** | `stop ISP-A` y `stop ISP-B` |
| **Verificación** | ping 100.64.30.1 → 0 % pérdida (ISP-C responde) |
| **Solución** | ISP-C asume como único proveedor |
| **Tiempo de recuperación** | < 5 s |
| **FCAPS** | **F** doble falla · **A** todo el tráfico por el respaldo · **P** continuidad |

---

## Caso 10 — Incidente de seguridad: acceso no autorizado

**Severidad:** Alta · **FCAPS:** S, F

| Campo | Detalle |
|---|---|
| **Caso** | Un cliente de la VLAN 10 intenta SSH a la administración |
| **Inyección** | `ssh admin@10.10.30.1` desde C-R01 |
| **Diagnóstico** | pfSense aplica la regla *Block TCP/22* y registra el paquete |
| **Solución** | El acceso se mantiene bloqueado; se documenta el intento |
| **Evidencias** | `capturas/pfsense/rules-check.png`, firewall log |
| **Tiempo de respuesta** | Inmediato (bloqueo) |
| **FCAPS** | **S** control de acceso · **F** detección/registro del evento |

---

## Caso 11 — CASO INTEGRADOR (F + C + A + P + S)

**Severidad:** Crítica · **FCAPS:** **F, C, A, P y S de forma conjunta**

> Requisito del PDF: "al menos un caso debe obligar a utilizar evidencias de F, C, A, P y S de manera conjunta."

| Fase | Función | Acción | Evidencia |
|---|---|---|---|
| 1 | **F** — Fallas | Se apaga ISP-A; pfSense conmuta a ISP-B/C | `caso1-failover.png` |
| 2 | **C** — Configuración | Se ajusta una reserva DHCP durante la incidencia, con respaldo previo | commit `configs/pfsense/conf2.php` |
| 3 | **A** — Consumo | ntopng muestra la migración de tráfico al proveedor de respaldo | dashboard ntopng |
| 4 | **P** — Desempeño | La latencia del enlace alterno permanece dentro del umbral (< 80 ms) | ping a ISP-B (0.9 ms) |
| 5 | **S** — Seguridad | Se verifica que no haya accesos no autorizados durante la falla | `rules-check.png` |
| 6 | Ticket | Se abre **TKT-20261126-001**, se documenta y se cierra | `05-SLA...` §3 |

**Resultado:** un único incidente que exige y demuestra las cinco funciones FCAPS de manera integrada, con evidencias de cada una.

**Tiempo total del incidente:** ~26 s (falla → conmutación → verificación → ticket).
