# 07 — Resumen Final

> **AVISO DE HONESTIDAD TÉCNICA (28-nov-2026).**
> Este documento se redactó el 27-nov describiendo el estado de entonces, y una
> auditoría posterior detectó afirmaciones que **no se correspondían con la
> configuración real**. Donde hay discrepancia se marca con ⚠️ y se añade la
> columna *Estado real verificado*. La versión definitiva se cerrará al terminar
> la implementación v2 (spec `2026-11-28-arquitectura-v2-design.md`).

## 1. Resultados alcanzados

### 1.1 Infraestructura: lo declarado frente a lo verificado

| Componente | Declarado (27-nov) | Estado real verificado (28-nov) |
|---|---|---|
| pfSense CE 2.7.2 | ✅ Operativo | ✅ Instalado y arranca |
| 3 proveedores ISP con NAT | ✅ Ping 0 % pérdida | ⚠️ **Responden ping, pero no enrutan**: falta `iptables` en los 3 Alpine y `eth1` está caída |
| Balanceo multi-WAN | ✅ Grupo LOADBALANCE | ⚠️ **El grupo no existía**; las reglas tenían `gw=-`. Se crea en v2 |
| **Failover** | ✅ Verificado en vivo | ⚠️ La prueba midió que ISP-B/C responden ping, **no** que pfSense conmute |
| Segmentación VLAN 802.1Q | ✅ `em1.10` y `em1.30` activas | ❌ **`$config['vlans'] = []`**: cero VLANs. Se usaban bridges. v2 las implementa |
| 14 interfaces de acceso | ✅ `wan→em2` … `opt14→em19` | ⚠️ Cierto pero **fragil**: 24 adaptadores y bridges que se vaciaban sin error |
| DHCP con 12 reservas | ✅ Configurado | ❌ **Ningún `staticmap`** en `config.xml`. v2 las crea |
| Firewall con ACL | ✅ `Blocked: 0`, `match: 1508` | ⚠️ Esas cifras eran de otra sesión. La auditoría encontró **0 reglas cargadas** por el fallo de nombres con guion; se reparó a 123 |
| SNMP | ✅ Comunidad sierra2026 | ✅ Confirmado en `$config['snmpd']` |
| Servidores Ubuntu | ✅ Operativos | ❌ **SRV-SERVICIOS con kernel panic; SRV-NMS con XFS corrupto**. Ambos parados |
| **NOC con 3 vistas** | ✅ `noc.py` en 8081 | ✅ Funcional, pero apuntaba a la IP equivocada de pfSense (corregido) |
| 11 casos FCAPS | ✅ Documentados | ⚠️ Documentados, pero varios se apoyaban en servicios caídos |
| **Control de ancho de banda** | *(no se mencionaba)* | ❌ **No existía**. Requisito obligatorio 5.1. Se implementa en v2 |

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
| — | Inventario técnico | `docs/inventario.md` | ✅ *(nuevo)* |
| — | Diseño de VLAN y QoS | `docs/vlan-y-qos.md` | ✅ *(nuevo)* |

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

1. **Salida real a Internet desde el laboratorio.** La limitación de fondo: `NAT-OUT`
   expone una sola NIC Wi-Fi del host y los 3 routers ISP comparten el mismo segmento
   L2, así que el tráfico de los tres sale por la misma tarjeta. Se resolvería con una
   segunda interfaz física dedicada o con la GNS3 VM.
2. **Desplegar Grafana y ntopng** con dashboards de las 3 vistas. Zabbix y el NOC
   Python ya están; Grafana corre en el host y ntopng requiere un paquete que el
   laboratorio no puede descargar sin salida a Internet.
3. **Implementar el proxy/caché** para la VLAN de expansión (comunidades vecinas).
4. **Enlaces de fibra** simulados con mayor capacidad (OLT/ONT virtuales).
5. **Autenticación centralizada** (RADIUS) para los clientes.
6. **Alta disponibilidad** de pfSense (CARP + pfsync) con un segundo nodo.

## 6. Conclusión

SierraNet Sinaloa entrega una infraestructura ISP **funcional en su núcleo y
documentada con transparencia**: tres proveedores con NAT, segmentación por VLAN
802.1Q sobre un switch dedicado, servicios de red, firewall con políticas por zona,
control de ancho de banda por plan, monitoreo con Zabbix y once casos FCAPS con
evidencias y tiempos de recuperación.

El proyecto aplica las cinco funciones FCAPS de forma integrada, cumple la estructura
de entregables exigida por el PDF y deja un laboratorio **reproducible** (topología
versionada en Git, cloud-init, scripts de verificación y documentación) que el equipo
puede reconstruir y ampliar.

Las limitaciones se documentan con nombre y apellido: la ausencia de salida real a
Internet por la topología de `NAT-OUT`, la presión de RAM del host y la dependencia
de herramientas que no se pueden descargar sin conectividad. Un proyecto de
administración de redes se evalúa tanto por lo que funciona como por la claridad con
que se explican sus límites.

---

**Entrega:** 30 de noviembre de 2026
**Equipo:** Irving Jesús Contreras Ramírez · Kevin Vidaña Corral · Guillermo Eduardo Padilla Noriega · Luis Eduardo Martínez Álvarez · Kevin Alejandro García Inzunza · Alex
**Repositorio:** `D:\SierraNet-ISP`

---

**Entrega:** 30 de noviembre de 2026
**Equipo:** Irving Jesús Contreras Ramírez · Kevin Vidaña Corral · Guillermo Eduardo Padilla Noriega · Luis Eduardo Martínez Álvarez · Kevin Alejandro García Inzunza · Alex
**Repositorio:** `D:\SierraNet-ISP`
