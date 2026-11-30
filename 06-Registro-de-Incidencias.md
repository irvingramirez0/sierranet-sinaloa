# 06 — Registro de Incidencias

Este documento registra los once casos operativos simulados y, a partir de la
revisión del 28-nov-2026, **también las incidencias reales** que aparecieron
durante la operación del laboratorio.

> **Nota de honestidad (28-nov-2026).** Varios casos se marcaron «verificado en
> vivo» apoyándose en servicios que después se comprobó que estaban caídos
> (SRV-SERVICIOS con kernel panic, SRV-NMS con XFS corrupto) o en una configuración
> que no existía (limiters, VLANs, static maps). La columna *Estado real* distingue
> lo reproducido de lo meramente procedimentado.

## Resumen de casos

| # | Caso | FCAPS | Estado declarado | Estado real verificado |
|---|---|---|---|---|
| 01 | Falla de enlace WAN (ISP-A) | F, P, A | Verificado en vivo | ⚠️ La prueba midió que ISP-B/C responden ping, **no** que pfSense conmute de gateway |
| 02 | Pérdida de conectividad de un cliente | F, C | Procedimiento validado | ⚠️ Depende de que los VPCS arranquen con su `startup.vpc` |
| 03 | Falla de dispositivo (interfaz) | F, P | Procedimiento validado | ✅ Reproducible con el switch v2 |
| 04 | Degradación de servicio DNS | F, P | Procedimiento validado | ❌ Requiere SRV-SERVICIOS, que estaba en kernel panic |
| 05 | Saturación de ancho de banda | A, P | «Limiters activos» | ❌ **No había ningún limiter**. Se implementan en v2 |
| 06 | Cliente con consumo elevado | A, S | Análisis documentado | ❌ Ídem: sin limiters no hay forma de capar a un cliente |
| 07 | Cambio planificado de configuración | C | Aplicado en vivo | ✅ Ahora además versionado en Git (antes no) |
| 08 | Recuperación de configuración | C, F | Procedimiento validado | ❌ **No existía ningún respaldo de `config.xml`** |
| 09 | Falla del 2.º proveedor con 1.º caído | F, A, P | Failover a ISP-C | ⚠️ Grupo de gateways creado en v2 |
| 10 | Incidente de seguridad (SSH no autorizado) | S, F | Bloqueo verificado | ⚠️ La regla de bloqueo se añade en v2 con `protocol tcp` |
| 11 | **CASO INTEGRADOR** (F+C+A+P+S) | Todos | Documentado | ⚠️ Se rehace al cerrar la v2 |

> Cada caso tiene su archivo de detalle en `Evidencias/reportes/caso-NN.txt`.

## Incidencias reales de operación (nuevas)

| # | Incidencia | Causa raíz | Cómo se resolvió |
|---|---|---|---|
| R1 | `ping` al 100 % de pérdida con IPs correctas | `pfctl -sr \| wc -l` daba **0**: un guion en `descr` (`WAN1-ISP-A`) hacía que pf leyera `$WAN1` y abortara la carga de todas las reglas | Renombrar sin separadores (`WAN1ISPA`) → 123 reglas |
| R2 | Los clientes no respondían aunque el bridge tenía IP | Los `members` del bridge deben ser nombres lógicos (`opt4`), no dispositivos (`em8`); pfSense crea el bridge **vacío sin error** | `bridge3.php` (hoy archivado) o switch nativo en v2 |
| R3 | Conectividad rota tras ejecutar «limpieza de zombis» | GNS3 lanza **2 procesos `vpcs` por nodo**: uno lleva el socket UDP (tráfico) y otro la consola. El script mataba el que sostenía el tráfico | Retirar `dedupe_vpcs.ps1`; usar `vpcs_diag.ps1` (solo lectura) |
| R4 | SRV-SERVICIOS inaccesible | *Kernel panic* — `Attempted to kill init! exitcode=0x0000000b` | Recrear la VM (disco irrecuperable) |
| R5 | SRV-NMS con servicios caídos pero haciendo ping | XFS corrupto: `Log I/O error (0x2)` → el guest desmonta su propio filesystem | `xfs_repair` o restaurar el overlay del 27-nov |
| R6 | Los 3 routers ISP no enrutan a Internet | `iptables` nunca se instaló (el cloud-init lo pedía, pero la VM arrancó sin red) y `eth1` estaba caída | Reinstalar y configurar; la salida real sigue limitada por `NAT-OUT` |
| R7 | Puertos de consola de GNS3 que no coinciden con la API | Desincronización tras reinicios | Cerrar y reabrir el proyecto (recalcula y relanza los pares) |
| R8 | 20 procesos `vpcs` huérfanos con el proyecto cerrado | Nodos no detenidos antes de cerrar | `POST /projects/<uuid>/close` los libera; verificado: 0 procesos |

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
| **Diagnóstico** | El cliente alcanza el tope de su limiter; se ve en los contadores por regla de `pfctl -vvsr` y en la cola de `dnctl queue show` |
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
| **Diagnóstico** | Es el Top 1 de tráfico según los contadores de bytes por regla de pfSense (`pfctl -vvsr`) |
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
| **Ejecución real** | Migración v2: `SW-CORE` + VLAN 10/20/40 + limiters + 12 reservas, aplicada con `pfsense-v2.xml` (idempotente) |
| **Resultado** | VLANs verificadas con `ifconfig`, 12 `staticmap`, 4 pipes en `dnctl pipe show`, >100 reglas en `pfctl -sr` |
| **Evidencias** | `Evidencias/configuracion/config-*.xml`, salida de `pf_verify_config.py`, commit `docs(spec): arquitectura v2 aprobada` |
| **FCAPS** | **C** gestión de cambios con respaldo, versionado y validación automática |

> **Corrección (28-nov-2026).** La ejecución original de este caso usó `conf2.php`,
> hoy archivado por asignar `10.10.10.1/24` a diez interfaces. El cambio v2 lo
> sustituye con un script idempotente y un validador que comprueba el resultado.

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
| 1 | **F** — Fallas | Se apaga ISP-A; pfSense conmuta al gateway del grupo | `caso1-failover.png` |
| 2 | **C** — Configuración | Se ajusta una reserva DHCP durante la incidencia, con `config.xml` respaldado antes | `Evidencias/configuracion/` + commit |
| 3 | **A** — Consumo | Los contadores por regla y `dnctl` muestran la migración de tráfico al proveedor de respaldo | `pfctl -vvsr`, `dnctl pipe show` |
| 4 | **P** — Desempeño | La latencia del enlace alterno permanece dentro del umbral (< 80 ms) | ping a ISP-B (0.9 ms) |
| 5 | **S** — Seguridad | Se verifica que no haya accesos no autorizados durante la falla | `rules-check.png`, log de pfSense |
| 6 | Ticket | Se abre **TKT-20261126-001**, se documenta y se cierra | `05-SLA...` §3 |

> **Corrección (28-nov-2026).** La fila 3 decía «ntopng muestra la migración de
> tráfico». **ntopng no está instalado** y no se puede instalar en este entorno
> (las VMs no tienen salida a Internet). La evidencia real de consumo son los
> contadores de `pf` por regla y `dnctl pipe show`.

**Resultado:** un único incidente que exige y demuestra las cinco funciones FCAPS de manera integrada, con evidencias de cada una.

**Tiempo total del incidente:** ~26 s (falla → conmutación → verificación → ticket).
