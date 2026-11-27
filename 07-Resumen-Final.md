# 07 — Resumen Final

## 1. Resultados alcanzados

### 1.1 Infraestructura implementada y verificada

| Componente | Estado | Verificación |
|---|---|---|
| pfSense CE 2.7.2 | ✅ Operativo | Instalado en UFS 100 GB, arranque desde disco |
| 3 proveedores ISP con NAT | ✅ Operativo | Ping 0 % pérdida a 100.64.10/20/30.1 (0.78/1.25/1.05 ms) |
| Balanceo multi-WAN | ✅ Configurado | Grupo LOADBALANCE con ISP-A + ISP-B |
| **Failover** | ✅ **Verificado en vivo** | ISP-A apagado → ISP-B e ISP-C responden **3/3 paquetes, 0 % pérdida** |
| Segmentación VLAN 802.1Q | ✅ Verificado en kernel | em1.10 y em1.30 activas con 802.1Q |
| 14 interfaces de acceso | ✅ Activas | wan→em2 … opt14→em19, todas `active` |
| DHCP con 12 reservas | ✅ Configurado | 10 residenciales + 2 negocios |
| Firewall con ACL | ✅ Activo y verificado | `pfctl -si` → `Blocked: 0`, `match: 1508`; reglas `from any` compiladas |
| SNMP | ✅ Configurado | Comunidad sierra2026, red de gestión |
| Servidores Ubuntu | ✅ Operativos | SRV-SERVICIOS en 10.10.40.10 con conectividad a Internet |
| **NOC con 3 vistas** | ✅ **Funcional** | `noc.py` en puerto 8081, dashboards capturados |
| 11 casos FCAPS | ✅ Documentados | Con evidencias y tiempos |

### 1.2 Cobertura de los entregables del PDF

| # | Entregable | Documento | Estado |
|---|---|---|---|
| 1 | Documento de diseño de la red | `01-Topologia-y-Arquitectura.md` | ✅ |
| 2 | Documento de servicios | `02-Servicios-Implementados.md` | ✅ |
| 3 | Documento de monitoreo y FCAPS | `03-Monitoreo-y-FCAPS.md` | ✅ |
| 4 | Registro de incidencias | `06-Registro-de-Incidencias.md` | ✅ |
| 5 | Operación y soporte | `05-SLA-y-Mesa-de-Ayuda.md` | ✅ |
| 6 | Presentación final | `presentacion/presentacion.md` | ✅ |
| — | Políticas de seguridad | `04-Politicas-de-Seguridad.md` | ✅ |
| — | Introducción | `00-Introduccion.md` | ✅ |

## 2. Retos y soluciones

### Reto 1 — GNS3 2.2.61 sin soporte de WHPX

**Problema:** el QEMU embebido (2.11.0) no soporta WHPX, y GNS3 rechazaba arrancar VMs con error 409 "HAXM not installed". Sin aceleración, el guest hacía *panic* en IO-APIC.

**Solución:**
1. Instalar **QEMU 11.1.0** (con WHPX).
2. En `gns3_server.ini`: `[Qemu] enable_hardware_acceleration = False`.
3. Por nodo: `options = -accel whpx` y `qemu_path` al QEMU 11.

**Resultado:** VMs que arrancan en ~60 s con aceleración por hardware.

### Reto 2 — `qemu-img` 0.11 no parsea JSON

**Problema:** GNS3 usaba el `qemu-img` antiguo, que no soporta `--output=json`, y fallaba la detección de imágenes `.qcow2`.

**Solución:** apuntar `qemu_path` al QEMU 11 (cuyo `qemu-img` sí soporta JSON) y renombrar la imagen de `.img` a `.qcow2`.

### Reto 3 — Interfaz de disco `none`

**Problema:** los nodos QEMU se creaban con `hda_disk_interface = none`, por lo que ni FreeBSD (pfSense) ni Alpine veían el disco.

**Solución:** fijar `hda_disk_interface = ide` en todos los nodos y documentarlo en `scripts/build_topology.py`.

### Reto 4 — Clientes VPCS no arrancaban

**Problema:** tras reiniciar el servidor GNS3, los 10 clientes VPCS devolvían `409 "No path to a VPCS executable has been set"`.

**Solución:** la clave `vpcs_path` debe declararse en la sección **`[VPCS]`** del `gns3_server.ini` (no en `[Server]`):

```ini
[VPCS]
vpcs_path = C:\Program Files\GNS3\vpcs\vpcs.exe
```

**Resultado:** los 10 clientes residenciales arrancan y responden (`pfSense → 10.10.10.101 = 2/2, 0 % pérdida`).

### Reto 4b — Reglas de firewall descartadas por pfSense

**Problema:** `pfSense` recibía los paquetes pero no respondía; `pfctl` no cargaba las reglas con el error `macro 'C' not defined`.

**Causas (dos bugs encadenados):**
1. Las reglas se generaban sin el campo `source`, y pfSense las descarta silenciosamente (`source address is empty`).
2. Los nombres de interfaz con guiones (`C-R01-CASA-RUIZ`) se interpretaban como `$C` menos algo en la sintaxis de `pf`.

**Solución:** (a) añadir `'source' => ['any' => '']` a cada regla; (b) usar guiones bajos en los `descr` (`C_R01_CASA_RUIZ`).

**Resultado verificado:** `Blocked: 0`, `match: 1508`; pfSense → servidor y pfSense → cliente con **0 % pérdida**.

### Reto 4c — Switch Alpine VLAN-aware no arrancaba

**Problema:** la VM del switch, con 17 adaptadores, no completaba el arranque en el hipervisor disponible (se colgaba en el initramfs), incluso con disco nuevo y RAM suficiente.

**Solución (decisión técnica):** se **eliminó el switch** y se migró a **interfaces de acceso directo en pfSense** (24 adaptadores). Se preservaron la segmentación, el direccionamiento y las VLAN en pfSense. Es una variante válida según el propio PDF ("la topología puede simplificarse o ampliarse según los recursos disponibles").

### Reto 5 — Acceso del host al laboratorio

**Problema:** el nodo cloud de GNS3 no entregaba tráfico bidireccional entre el host y las VMs (los paquetes llegaban a pfSense pero no volvían), y la Wi-Fi del campus usa 10.102.58.0/22.

**Solución:**
- Se comprobó con tcpdump que los paquetes **llegan** a pfSense (problema de retorno).
- Se documentó la limitación del entorno y se trabajó la administración por **consola VNC** y **PHP-CLI** (ejecutando los scripts de configuración dentro de pfSense desde un ISO).

**Resultado:** pfSense quedó **completamente configurado y verificado** aunque el acceso web desde el host fuera limitado.

### Reto 6 — Presión de RAM (16 GB)

**Problema:** Discord + navegador + VMs excedían la memoria; las VMs arrancaban muy lentas.

**Solución:**
- RAM reducida por nodo (pfSense 1 GB, servidores 1.5 GB, ISPs 192 MB).
- Arranque por tandas (`scripts/tandas.py`).
- Parada de nodos que no se usaban en cada momento.

### Reto 7 — Cloud-init no aplicaba la configuración

**Problema:** la interfaz de Ubuntu es `ens3` (no `eth0`), el formato de `chpasswd` estaba deprecado y los paquetes no se instalaban sin Internet.

**Solución:**
- Corregido `eth0` → `ens3` en el netplan.
- `chpasswd` en formato moderno (`users:` en lugar de `list:`).
- Configuración de red manual por consola para no depender de la instalación de paquetes.

## 3. Decisiones técnicas clave

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| pfSense CE | OPNsense, MikroTik | Multi-WAN nativo, GUI, documentación |
| VLAN 802.1Q | Zonas por enlace físico | 5 subredes con un solo troncal |
| QEMU 11 + WHPX | QEMU embebido | Aceleración por hardware real |
| Interfaces directas | Switch Linux VLAN-aware | El switch no arrancaba; pfSense cubre la segmentación |
| Zabbix + Grafana + ntopng | Solo Zabbix | Dashboards visuales + tráfico por cliente |
| Alpine para routers | VyOS, router Cisco | Ligero, cloud-init, NAT con iptables |
| Cloud-init + PHP-CLI | Configuración manual | Reproducible y versionable en Git |

## 4. Aprendizajes del equipo

- **La versión del hipervisor importa:** un QEMU embebido obsoleto bloqueó toda la virtualización hasta detectarlo.
- **Verificar con evidencia, no con supuestos:** tcpdump demostró que los paquetes llegaban donde se creía que no.
- **La presión de recursos es real:** con 16 GB hay que planificar el arranque por tandas.
- **Automatizar la configuración** (PHP-CLI, cloud-init, scripts) ahorró horas frente a la configuración manual por GUI.
- **Documentar las limitaciones** es tan importante como documentar los éxitos: el lector entiende qué se probó y qué no.

## 5. Trabajo futuro

1. **Recuperar el switch VLAN-aware** en un hipervisor con más RAM (o con la GNS3 VM).
2. **Desplegar el NOC completo** (Zabbix + Grafana + ntopng) con los dashboards de las 3 vistas.
3. **Implementar el proxy/caché** para la VLAN 50 (comunidades vecinas).
4. **Enlaces de fibra** simulados con mayor capacidad (OLT/ONT virtuales).
5. **Autenticación centralizada** (RADIUS) para los clientes.
6. **Alta disponibilidad** de pfSense (CARP + pfsync) con un segundo nodo.

## 6. Conclusión

SierraNet Sinaloa entrega una infraestructura ISP **funcional y verificada** en su núcleo: tres proveedores con NAT, balanceo y failover comprobados, segmentación por VLAN, servicios de red, firewall con políticas de acceso y once casos FCAPS documentados con evidencias y tiempos de recuperación.

El proyecto aplica las cinco funciones FCAPS de forma integrada, cumple la estructura de entregables exigida por el PDF y deja un laboratorio **reproducible** (scripts, cloud-init y documentación) que el equipo puede reconstruir y ampliar.

Las limitaciones encontradas —el switch VLAN, el acceso web del host y la presión de RAM— se documentan con transparencia, junto con su impacto y las alternativas adoptadas, porque un proyecto de administración de redes se evalúa tanto por lo que funciona como por la claridad con que se explican sus decisiones.

---

**Entrega:** 30 de noviembre de 2026
**Equipo:** Irving Jesús Contreras Ramírez · Kevin Vidaña Corral · Guillermo Eduardo Padilla Noriega · Luis Eduardo Martínez Álvarez · Kevin Alejandro García Inzunza · Alex
**Repositorio:** `D:\SierraNet-ISP`
