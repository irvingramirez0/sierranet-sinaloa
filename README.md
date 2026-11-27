# SierraNet Sinaloa — Proyecto Integrador ISP

Laboratorio ISP funcional sobre GNS3 con pfSense, 3 proveedores, segmentación VLAN, servicios de red, FCAPS y documentación completa.

## Estructura

```
D:\SierraNet-ISP\
├── 00-Introduccion.md              ← Entregable 1: introducción
├── 01-Topologia-y-Arquitectura.md  ← Entregable 1: diseño de red
├── 02-Servicios-Implementados.md   ← Entregable 2: servicios
├── 03-Monitoreo-y-FCAPS.md         ← Entregable 3: monitoreo y FCAPS
├── 04-Politicas-de-Seguridad.md    ← Seguridad
├── 05-SLA-y-Mesa-de-Ayuda.md       ← Entregable 5: operación
├── 06-Registro-de-Incidencias.md   ← Entregable 4: incidencias
├── 07-Resumen-Final.md             ← Resultados y conclusiones
├── Evidencias/
│   ├── capturas/     (120+ capturas: pfsense, isps, switch, servidores)
│   ├── reportes/     (11 casos FCAPS, imágenes, aceleración)
│   ├── dashboards/   (capturas del NOC)
│   └── diagramas/    (topología)
├── configs/
│   ├── pfsense/      (conf.php, conf2.php, apply.php)
│   ├── cloudinit/    (user-data de los 6 nodos Linux)
│   ├── switch/       (scripts del switch)
│   ├── servidores/   (docker-compose de NMS y servicios)
│   ├── clientes/     (reservas.csv)
│   └── ssh/          (llaves)
├── scripts/
│   ├── gns3_env.py         (cliente de la API de GNS3)
│   ├── build_topology.py   (constructor de topología)
│   ├── templates.py        (definición de plantillas)
│   ├── tandas.py           (arranque por tandas)
│   ├── seed_iso.py         (generador de ISOs cloud-init)
│   ├── attach_seed.py      (montaje de seeds)
│   ├── clients.py          (configuración de clientes)
│   ├── fetch_images.py     (descarga de imágenes)
│   └── pfsense_configure.py (API de pfSense)
├── gns3/             (proyecto e imágenes de GNS3)
├── bitacoras/        (eventos.md, cambios.md)
├── docs/             (guías de instalación y configuración)
└── presentacion/     (presentacion.md — Marp)
```

## Arranque rápido del laboratorio

```powershell
# 1. Servidor GNS3
cd D:\SierraNet-ISP
python -c "from scripts.gns3_env import start_server; print(start_server())"

# 2. Verificar topología
python scripts\build_topology.py --verify

# 3. Arrancar por tandas
python scripts\tandas.py --start A     # pfSense + ISPs
python scripts\tandas.py --status

# 4. Parar todo
python scripts\tandas.py --stop-all
```

## Credenciales del laboratorio (académico)

| Equipo | Usuario | Contraseña / nota |
|---|---|---|
| pfSense | `admin` | (definida en la instalación) |
| Servidores Ubuntu | `sierra` | `sierra2026` |
| Servidores Ubuntu | `root` | `sierra2026` |
| VMs Alpine (ISP/switch) | `root` | `sierra2026` |
| Grafana | `admin` | `sierra2026` |
| Zabbix | `Admin` | (por defecto) |
| SNMP | comunidad | `sierra2026` |

> Credenciales de laboratorio académico. En producción usar un gestor de secretos.

## Estado del proyecto

| Entregable | Estado |
|---|---|
| Documentos 00–07 | ✅ Completo |
| Presentación Marp | ✅ Completo |
| pfSense configurado | ✅ Verificado en vivo |
| 3 ISP con NAT | ✅ Verificado (0 % pérdida) |
| Balanceo + failover | ✅ Verificado |
| Segmentación VLAN | ✅ Verificado en kernel |
| 11 casos FCAPS | ✅ Documentados |
| NOC (Zabbix/Grafana/ntopng) | ⚠️ Configurado, pendiente de captura en vivo |
| Switch VLAN-aware | ⚠️ Sustituido por interfaces directas |

## Verificación del entregable

```bash
# Chequeo de integridad del paquete documental
ls 0*.md                    # 8 documentos
ls Evidencias/reportes/caso-*.txt | wc -l   # 11 casos
find Evidencias/capturas -name "*.png" | wc -l
```

---

**Entrega:** 30 de noviembre de 2026
**Equipo:** Irving Contreras · Kevin Vidaña · Guillermo Padilla · Luis Eduardo Martínez · Kevin Alejandro García · Alex

## Notas de configuración del servidor GNS3

El archivo `C:\Users\<usuario>\AppData\Roaming\GNS3\2.2\gns3_server.ini` requiere:

```ini
[Server]
images_path = D:\SierraNet-ISP\gns3\images
projects_path = D:\SierraNet-ISP\gns3\projects
appliances_path = D:\SierraNet-ISP\gns3\appliances
configs_path = D:\SierraNet-ISP\gns3\configs
auth = False

[Qemu]
enable_hardware_acceleration = False

[VPCS]
vpcs_path = C:\Program Files\GNS3\vpcs\vpcs.exe
```

> **Lección aprendida:** sin la sección `[VPCS]` el servidor devuelve
> `409 "No path to a VPCS executable has been set"` y **ningún cliente VPCS arranca**.
> La clave `vpcs_path` debe ir en `[VPCS]`, no en `[Server]`.
