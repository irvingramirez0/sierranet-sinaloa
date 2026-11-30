# SierraNet Sinaloa — Proyecto Integrador ISP

Laboratorio ISP funcional sobre GNS3 con pfSense, 3 proveedores, segmentación VLAN
802.1Q real, servicios de red, control de ancho de banda, FCAPS y documentación
completa.

> **Fuente de verdad: `ESQUEMA.md`** en la raíz. Todo lo que no esté ahí no
> existe para el proyecto. `esquema.json` se genera de ese archivo y de él
> salen el `config.xml`, el `ipam.json` y las reservas de clientes.
>
> **Estado (29-nov-2026):** laboratorio operativo y verificado en el router:
> 3 VLAN 802.1Q sobre el tronco `em8`, ruta por defecto por WAN1, 4 limiters
> dummynet en el kernel y 116 reglas cargadas. Ver `ESTADO-Y-REANUDACION.md`
> para el arranque y `docs/inventario.md` para el inventario medido.

## Instalación

```bash
pip install -r requirements.txt
```

## Verificación

```bash
python -I scripts/esquema_a_json.py --check   # el JSON coincide con ESQUEMA.md
python -I scripts/verificar_todo.py           # VERDE o ROJO
python -I scripts/verificar_todo.py --vivo    # ademas, contra el router
```

Ninguna configuración se aplica sin `VERDE`.

## Estructura

```
D:\SierraNet-ISP\
├── ESQUEMA.md                      ← ÚNICA FUENTE DE VERDAD (empieza aquí)
├── esquema.json                    ← generado de ESQUEMA.md, no editar
├── 00-Introduccion.md              ← Entregable 1: introducción
├── 01-Topologia-y-Arquitectura.md  ← Entregable 1: diseño de red
├── 02-Servicios-Implementados.md   ← Entregable 2: servicios
├── 03-Monitoreo-y-FCAPS.md         ← Entregable 3: monitoreo y FCAPS
├── 04-Politicas-de-Seguridad.md    ← Seguridad
├── 05-SLA-y-Mesa-de-Ayuda.md       ← Entregable 5: operación
├── 06-Registro-de-Incidencias.md   ← Entregable 4: incidencias
├── 07-Resumen-Final.md             ← Resultados y conclusiones
├── ESTADO-Y-REANUDACION.md         ← Estado medido + arranque + credenciales
├── Evidencias/
│   ├── capturas/     (120+ capturas: pfsense, isps, switch, servidores)
│   ├── reportes/     (11 casos FCAPS, imágenes, aceleración)
│   ├── dashboards/   (capturas del NOC)
│   ├── configuracion/(config.xml respaldado de pfSense)
│   └── diagramas/    (topología)
├── docs/
│   ├── inventario.md       ← inventario real extraído del .gns3
│   ├── vlan-y-qos.md       ← diseño de VLAN y limitadores
│   ├── guia-pfsense.md     ← instalación y configuración del router
│   ├── guia-isps.md        ← routers proveedor
│   └── guia-topologia-gns3.md
├── configs/
│   ├── pfsense/
│   │   ├── pfsense-v2.xml (via pf_apply_config.py)  ← configuración completa idempotente (v2)
│   │   └── retirados/      ← scripts peligrosos archivados
│   ├── cloudinit/    (user-data de los nodos Linux)
│   ├── servidores/   (noc.py, docker-compose)
│   ├── clientes/     (reservas.csv)
│   └── ipam.json     (fuente de verdad del direccionamiento)
├── scripts/
│   ├── tandas.py            (arranque por tandas)
│   ├── verify_ipam.py       (valida el direccionamiento)
│   ├── pf_verify_config.py  (valida el config.xml contra el modelo v2)
│   ├── pf_dump_config.py    (respaldo del config.xml)
│   ├── clients.py           (configuración de clientes)
│   ├── nms_nic.py           (reenvío de puerto al frontend Zabbix)
│   ├── vpcs_diag.ps1        (diagnóstico de sockets VPCS, solo lectura)
│   ├── retirados/           (dedupe_vpcs.ps1, vpcs_dedupe.ps1)
│   └── boot_noc.sh          (arranque completo del NOC)
├── gns3/             (proyecto e imágenes de GNS3)
│   └── images/retiradas/   (12 ISOs seed obsoletas)
├── bitacoras/        (eventos.md, cambios.md)
└── presentacion/     (presentacion.md + guion-demo.md)
```

## Arranque rápido del laboratorio

```powershell
cd D:\SierraNet-ISP

# 1. Comprobar RAM libre (necesita ~5 GB)
powershell -NoProfile -Command "\$os=Get-CimInstance Win32_OperatingSystem; 'Libre: {0:N2} GB' -f (\$os.FreePhysicalMemory/1MB)"

# 2. Arrancar por tandas, en este orden
python scripts\tandas.py --start A --wait 240     # pfSense + ISPs
python scripts\tandas.py --start B --wait 30      # SW-CORE
python scripts\tandas.py --start C --wait 420     # servidores
python scripts\tandas.py --start D --wait 180     # 10 VPCS residenciales
python scripts\tandas.py --start E --wait 60      # 2 VPCS de negocio

# 3. Ver estado
python scripts\tandas.py --status

# 4. Parar todo
python scripts\tandas.py --stop-all
```

## Verificación

```powershell
python scripts\verify_ipam.py                    # direccionamiento coherente
python scripts\pf_verify_config.py <config.xml>  # config.xml conforme al modelo v2
```

## Credenciales del laboratorio (académico)

| Equipo | Usuario | Contraseña / nota |
|---|---|---|
| pfSense | `admin` / `root` | `sierra2026` |
| Servidores Ubuntu | `sierra` / `root` | `sierra2026` |
| VMs Alpine (ISP) | `root` | `sierra2026` |
| Grafana | `admin` | `sierra2026` |
| Zabbix | `Admin` | `zabbix` |
| SNMP | comunidad | `sierra2026` |

> Credenciales de laboratorio académico aislado. **No reutilizar en ningún sistema real.**

## Estado del proyecto

| Componente | Estado |
|---|---|
| Documentos 00–07 | ✅ Completo, con correcciones de honestidad técnica |
| Presentación + guion de demo | ✅ Completo |
| pfSense configurado | ⚠️ v1 roto por 0 reglas; v2 lo reconfigura desde cero |
| 3 ISP con NAT | ⚠️ Responden ping; no enrutan (falta `iptables`) |
| Balanceo + failover | ⚠️ Grupo creado en v2; en v1 las reglas tenían `gw=-` |
| Segmentación VLAN | ⚠️ v1 sin VLANs; v2 implementa VLAN 10/20/40 reales |
| Control de ancho de banda | ⚠️ v1 inexistente; v2 crea 4 limiters |
| 12 reservas DHCP | ⚠️ v1 sin `staticmap`; v2 las crea |
| 11 casos FCAPS | ⚠️ Documentados; varios se apoyaban en servicios caídos |
| NOC (Zabbix + NOC Python) | ✅ Implementado; Zabbix requiere reparar el NMS |
| Grafana | ⚠️ En el host Windows, pendiente de configurar el datasource |
| ntopng | ❌ No instalable (sin salida a Internet desde el laboratorio) |
| Switch | ⚠️ v1 con bridges; v2 introduce `SW-CORE` nativo |

## Verificación del entregable

```bash
# Chequeo de integridad del paquete documental
ls 0*.md                                     # 8 documentos
ls Evidencias/reportes/caso-*.txt | wc -l    # 11 casos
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

## Reglas que no se pueden romper

1. **Ningún `descr` de interfaz de pfSense lleva `-`, `_`, `.` ni espacio.** Un guion
   hace que `pfctl` aborte la carga de **todas** las reglas (`pfctl -sr | wc -l` = 0).
2. **No matar los procesos `vpcs` "duplicados".** Son 2 por nodo a propósito: uno
   lleva el socket UDP del tráfico y otro la consola.
3. **No ejecutar `configs/pfsense/retirados/ipmap.php` ni `bridgefix.php`.** Hacen
   `$config['filter']['rule'] = array()` y borran todas las reglas.
4. **No cerrar el proyecto GNS3 con nodos arrancados** sin `--stop-all` antes: deja
   procesos huérfanos que consumen RAM.
