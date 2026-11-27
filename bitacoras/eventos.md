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

## Supuestos y limitaciones registrados

- El laboratorioopera sobre un único host de 16 GB RAM → arranque por tandas.
- El nodo cloud de GNS3 no entrega tráfico bidireccional con el host → administración por consola VNC y PHP-CLI.
- El switch VLAN-aware se sustituyó por interfaces directas (decisión documentada).
- Las capturas del NOC en vivo dependen de la disponibilidad de SRV-NMS.
