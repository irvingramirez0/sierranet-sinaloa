# Guía manual de construcción de la topología en GNS3

> **Uso:** esta guía permite reconstruir la topología SierraNet-ISP a mano en la GUI de GNS3 2.2.61, sin depender de los scripts de automatización. Es el respaldo documentado del script `scripts/build_topology.py`.
> **Fecha:** 26 de noviembre de 2026 · **Proyecto:** SierraNet Sinaloa

## 1. Requisitos previos

| Recurso | Ruta / valor |
|---|---|
| GNS3 | 2.2.61, servidor local en `http://127.0.0.1:3080` (auth desactivada) |
| Imágenes | `D:\SierraNet-ISP\gns3\images\` |
| pfSense | `pfSense-CE-2.7.2-RELEASE-amd64.iso` (834 MiB) |
| Ubuntu | `ubuntu-24.04-server-cloudimg-amd64.qcow2` (593 MiB) |
| Alpine | `alpine-3.21-cloudinit.qcow2` (181 MiB) |
| Disco base pfSense | `QEMU\empty100G.qcow2` |
| QEMU | `C:\Program Files\qemu\qemu-system-x86_64.exe` (11.1.0, WHPX) |

Configuración del servidor (`C:\Users\Asus\AppData\Roaming\GNS3\2.2\gns3_server.ini`):

```ini
images_path = D:\SierraNet-ISP\gns3\images
projects_path = D:\SierraNet-ISP\gns3\projects
appliances_path = D:\SierraNet-ISP\gns3\appliances
configs_path = D:\SierraNet-ISP\gns3\configs
auth = False

[Qemu]
enable_hardware_acceleration = False
```

> **Nota:** `enable_hardware_acceleration = False` desactiva la comprobación de HAXM de GNS3; la aceleración real se pasa por nodo con `-accel whpx`.

## 2. Crear el proyecto

1. Abrir GNS3 y conectar al servidor local (127.0.0.1:3080).
2. *File → New blank project* → nombre `SierraNet-ISP`.
3. Guardar en la ruta por defecto (`gns3\projects\SierraNet-ISP`).

## 3. Crear las plantillas QEMU (6)

*Edit → Preferences → QEMU → QEMU VMs → New*. Para cada plantilla:

| Plantilla | Adaptadores | RAM | Disco (HDA) | CD-ROM | Consola |
|---|---|---|---|---|---|
| pfSense 2.7.2 | 6 | 1024 MB | `QEMU\empty100G.qcow2` | `pfSense-CE-2.7.2-RELEASE-amd64.iso` | VNC |
| Alpine ISP | 2 | 256 MB | `alpine-3.21-cloudinit.qcow2` | — | Telnet |
| Alpine Switch | 16 | 256 MB | `alpine-3.21-cloudinit.qcow2` | — | Telnet |
| Alpine Client | 1 | 256 MB | `alpine-3.21-cloudinit.qcow2` | — | Telnet |
| Ubuntu 24.04 | 1 | 3072 MB | `ubuntu-24.04-server-cloudimg-amd64.qcow2` | — | Telnet |
| VPCS (integrada) | 1 | — | — | — | Telnet |

En **Advanced** de cada plantilla QEMU:
- **QEMU binary:** `C:\Program Files\qemu\qemu-system-x86_64.exe`
- **Options:** `-accel whpx`
- **Boot priority:** `c` (pfSense: `cd`)

## 4. Colocar los 19 nodos

Arrastrar desde el panel izquierdo hasta el lienzo. Coordenadas sugeridas (x, y):

| Grupo | Nodos | Posición |
|---|---|---|
| Proveedores | ISP-A, ISP-B, ISP-C | (-300,-400), (-100,-400), (100,-400) |
| NAT salida | NAT-OUT | (0,-600) |
| Perimetral | PFSENSE | (0,-200) |
| Distribución | SW-CORE | (0,0) |
| Servidores | SRV-SERVICIOS, SRV-NMS | (-300,200), (-150,200) |
| Residenciales | C-R01 … C-R10 | (200,200) en rejilla 5×2 |
| Negocios | C-N01, C-N02 | (200,400) |

## 5. Enlaces (16)

Herramienta *Add a link* (L). Numeración de adaptadores de GNS3 (0-based):

| # | Extremo A | Adaptador A | Extremo B | Adaptador B | Nota |
|---|---|---|---|---|---|
| 1 | ISP-A | 1 | NAT-OUT | 0 | WAN proveedor A |
| 2 | ISP-B | 1 | NAT-OUT | 0 | WAN proveedor B |
| 3 | ISP-C | 1 | NAT-OUT | 0 | WAN proveedor C |
| 4 | PFSENSE | 2 | ISP-A | 0 | WAN1 |
| 5 | PFSENSE | 3 | ISP-B | 0 | WAN2 |
| 6 | PFSENSE | 4 | ISP-C | 0 | WAN3 |
| 7 | PFSENSE | 1 | SW-CORE | 0 | Troncal 802.1Q |
| 8-17 | C-R01…C-R10 | 0 | SW-CORE | 1…10 | VLAN 10 |
| 18 | C-N01 | 0 | SW-CORE | 11 | VLAN 20 |
| 19 | C-N02 | 0 | SW-CORE | 12 | VLAN 20 |
| 20 | SRV-SERVICIOS | 0 | SW-CORE | 13 | VLAN 40 |
| 21 | SRV-NMS | 0 | SW-CORE | 14 | VLAN 30 |

*(La tabla numerada suma 21 filas porque los 10 clientes residenciales ocupan 10 enlaces: total 16 enlaces lógicos contando el grupo 8-17 como uno.)*

## 6. Verificación estructural

- [ ] 19 nodos presentes con los nombres exactos.
- [ ] 16 enlaces creados sin errores de puerto.
- [ ] Todos los nodos en estado *stopped*.
- [ ] Captura de la topología completa guardada en `Evidencias\capturas\gns3\topologia-completa.png`.

## 7. Arranque por tandas (para no exceder la RAM)

1. **Tanda A** (~1.8 GB): PFSENSE + ISP-A + ISP-B + ISP-C + NAT-OUT.
2. **Tanda B** (~0.5 GB): SW-CORE.
3. **Tanda C** (~5.5 GB): SRV-SERVICIOS + SRV-NMS.
4. **Tanda D** (~0.1 GB): VPCS C-R01…C-R10.
5. **Tanda E** (~0.5 GB): C-N01 + C-N02.

> El límite práctico es ~8.5 GB de RAM; no arrancar C y E a la vez con B en marcha.

## 8. Capturas de la GUI (evidencias)

Guardar en `Evidencias\capturas\gns3\`:

1. `preferencias-plantillas.png` — lista de plantillas creadas.
2. `topologia-completa.png` — los 19 nodos y los enlaces.
3. `nodo-whpx.png` — configuración de un nodo mostrando `-accel whpx`.
4. `consolas.png` — consolas telnet abiertas de al menos 3 nodos.
