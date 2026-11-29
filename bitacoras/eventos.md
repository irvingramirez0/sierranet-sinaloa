# Bitácora de eventos — SierraNet Sinaloa

> Registro cronológico de lo ocurrido durante el diseño e implementación del laboratorio ISP.

## 26 de noviembre de 2026

| Hora | Evento | Impacto | Acción tomada |
|---|---|---|---|
| 09:30 | Lectura del PDF del proyecto | — | Análisis de requisitos y alcance |
| 09:45 | Extracción del texto del PDF | — | Documento de trabajo generado |
| 10:00 | Verificación del entorno (16 GB RAM, i5-12500H, GNS3 2.2.61) | — | Recursos confirmados |
| 10:15 | Aprobación de decisiones de diseño con el equipo | — | Stack: pfSense + Zabbix + Grafana |
| 10:50 | Servidor GNS3 configurado en D:\ sin auth | Reinicio | Rutas e imágenes movidas a D: |
| 11:00 | Descarga de imágenes base (pfSense, Ubuntu, Alpine) | — | 4 imágenes verificadas |
| 11:55 | **Hallazgo:** GNS3 2.2.61 no soporta WHPX | Crítico | Instalación de QEMU 11.1 |
| 12:10 | QEMU 11.1 instalado con WHPX | — | `-accel whpx` habilitado |
| 12:30 | Smoke test de VM Ubuntu con WHPX | — | Arranque OK en ~60 s |
| 13:00 | `[Qemu] enable_hardware_acceleration = False` aplicado | — | GNS3 acepta VMs |
| 13:20 | Topología construida (20 nodos / 21 enlaces) | — | `build_topology.py` |
| 13:50 | Guía manual de topología escrita | — | `docs/guia-topologia-gns3.md` |
| 14:00 | Instalación de pfSense desde ISO | — | UFS, 100 GB |
| 14:30 | **Hallazgo:** disco `interface=none` invisible | Crítico | Cambio a `hda_disk_interface=ide` |
| 15:00 | pfSense instalado y con interfaces asignadas | — | WAN=em2, LAN=em1 |
| 15:30 | Seed cloud-init con contraseña root | — | Alpine accesible |
| 16:00 | Diagnóstico de acceso host↔lab (tcpdump) | — | Paquetes llegan a pfSense |
| 16:30 | Ruta asimétrica detectada en pfSense | — | Subred exclusiva 192.168.99.0/24 |
| 17:30 | **VLANs 802.1Q aplicadas al kernel** | Hito | em1.10 y em1.30 activas |
| 18:00 | Configuración por PHP-CLI validada | Hito | `conf.php` + `apply.php` |
| 18:30 | **Hallazgo:** switch Alpine no arranca con 17 NICs | Crítico | Decisión: interfaces directas |
| 19:00 | Migración a 14 interfaces directas en pfSense | Hito | `conf2.php` + `apply.php` |
| 19:05 | **Caso FCAPS 01:** caída de ISP-A | — | Failover verificado (0 % pérdida) |
| 19:20 | ISPs con NAT operativos | Hito | ping 0 % pérdida a 100.64.10/20/30.1 |
| 19:30 | NAT a Internet verificado | Hito | ISP-A responde Redirect Host |
| 19:45 | SRV-SERVICIOS con IP 10.10.40.10 | — | Red configurada por consola |
| 20:00 | 11 casos FCAPS documentados | Hito | `Evidencias/reportes/caso-01..11.txt` |
| 20:30 | 8 documentos del proyecto escritos | Hito | `00` a `07` |
| 21:00 | Presentación Marp (21 diapositivas) | Hito | `presentacion/presentacion.md` |

## Sesión 2026-11-28 — Recuperación tras apagón y NOC Zabbix operativo

| Hora | Acción | Tipo | Resultado |
|---|---|---|---|
| 09:00 | Verificación de `D:` tras reconexión del disco | — | `MSI S270 960GB` Online/Healthy, 507 GB libres |
| 09:15 | `qemu-img check` de appliance y 5 overlays | Hito | **0 errores** en los 6 discos virtuales |
| 09:30 | Respaldo del appliance fuera de `D:` | Hito | `C:/SierraNet-Backup/appliance-pre-demo.qcow2` |
| 10:00 | Arranque tanda A (PFSENSE + 3 ISP) | — | 4/4 `started` |
| 10:30 | Diagnóstico: pfSense sin `inet` en em7 y `macro 'WAN1' not defined` | Crítico | Causa: separadores en nombres de interfaz |
| 11:00 | Primer fix con guion bajo (`WAN1_ISP_A`) | — | **Falla**: pf define la macro larga primero |
| 12:00 | Fix definitivo: `WAN1ISPA` sin separadores + `rc.reload_all` | Hito | **228 reglas, 0 errores, em7 = 10.10.30.1** |
| 12:30 | `bsnmpd` con módulos `pf`/`netgraph` y comunidad `sierra2026` | Hito | **0 items en error** (antes 303) |
| 13:00 | Fix del agente: `ListenIP` y `Server` incluyen 10.10.30.10 | Hito | `zabbix_get agent.ping = 1` |
| 14:00 | Creación de 9 triggers FCAPS (WAN, gestión, latencia, agente) | — | 9/9 creados |
| 14:30 | Media type `SierraNet-Log` + acción `SierraNet-NOC-Alertas` | — | Script en `/usr/lib/zabbix/alertscripts` |
| 15:00 | Servicio `WAN residencial` + **SLA WAN 99 % mensual** | Hito | `sla.get` activo, `slo=99` |
| 15:30 | 3 dashboards propios del NOC | — | Vista 1, Vista 2, Vista 3 |
| 16:00 | Diagnóstico VPCS: dos procesos por nodo, socket en el duplicado | Crítico | Limitación de uBridge documentada |
| 17:00 | Segundo apagón → `mysqld` con `Error 17 (File exists)` | Crítico | Socket huérfano; `rm mysql.sock` → 4 servicios `active` |
| 18:00 | Recuperación completa vía `scripts/pf_recover.sh` | Hito | 228 reglas, 5 ZABBIX, SNMP OK, ping NMS 0 % |
| 19:00 | Capturas del frontend real con Chrome headless | Hito | 8 vistas + 5 exportaciones JSON |
| 19:30 | Documentación del NOC y de las incidencias | — | `03-Monitoreo-y-FCAPS.md` ampliado |

### Lecciones registradas

1. **El renombrado de interfaces debe preceder a `rc.reload_all`**: ese script
   reescribe `config.xml` desde memoria y deshace cualquier `sed` posterior.
2. **Guion y guion bajo rompen pf igual**: `$WAN1-ISPA` y `$WAN1_ISPA` se leen como
   macro `WAN1` + resto. Solo funciona un nombre sin separadores.
3. **`pf_recover.sh` es el punto de recuperación único**: hace respaldo, renombra,
   recarga, regenera reglas, levanta SNMP y verifica en un solo paso.
4. **El socket de MySQL sobrevive a apagones**: borrarlo antes de arrancar.

## Supuestos y limitaciones registrados

- El laboratorioopera sobre un único host de 16 GB RAM → arranque por tandas.
- El nodo cloud de GNS3 no entrega tráfico bidireccional con el host → administración por consola VNC y PHP-CLI.
- El switch VLAN-aware se sustituyó por interfaces directas (decisión documentada).
- Las capturas del NOC en vivo dependen de la disponibilidad de SRV-NMS.

---

## 2026-11-28 20:00–21:00 — Auditoría de arquitectura y parada limpia

| Hora | Evento | Resultado |
|---|---|---|
| 20:35 | Respaldo de `.gns3`, `ipam.json`, `reservas.csv`, `noc.py`, `bridge3.php` | `respaldos/2026-11-28/`, 5 archivos |
| 20:36 | Inventario de procesos huérfanos | 20 `vpcs` (205 MB) + 17 `ubridge` (~200 MB) |
| 20:37 | `POST /projects/<uuid>/close` | Liberó **todos** los procesos: 0 `vpcs`, 0 `ubridge`, 0 `qemu` |
| 20:40 | Reescritura de `ESTADO-Y-REANUDACION.md` | Estado medido y procedimiento de arranque |
| 20:45 | Corrección de `noc.py` | IP de pfSense y nombres de interfaz |
| 20:50 | `ipam.json` al modelo v2 + `verify_ipam.py` | 17 OK, 0 errores |
| 21:00 | Revisión de `pfsense-v2.php` | 4 defectos propios detectados y corregidos |

**Observación:** cerrar el proyecto con la API es más limpio que matar procesos por
nombre. Los 20 procesos `vpcs` y los 17 `ubridge` desaparecieron sin intervención
manual, lo que confirma que el "problema de zombis" era en realidad un cierre
incompleto del proyecto.

**Corrección de un diagnóstico previo:** `boot_noc.sh` abortaba cuando contaba más
de 10 procesos `vpcs`. Esa comprobación partía de una premisa falsa y habría
bloqueado un laboratorio perfectamente sano. Sustituida por `vpcs_diag.ps1`, que
comprueba lo que importa: que cada nodo tenga un proceso con socket UDP.
