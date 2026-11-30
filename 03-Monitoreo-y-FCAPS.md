# 03 — Monitoreo y FCAPS

## 1. Arquitectura del NOC

El Network Operations Center (NOC) de SierraNet se implementó como un **servicio propio sin dependencias externas** (`configs/servidores/noc.py`), servido en el puerto **8081** de SRV-SERVICIOS (10.10.40.10).

> **Estado del documento (28-nov-2026).** Zabbix 7.0.32 y el NOC Python están
> implementados y capturados. Grafana corre **en el host Windows** (`:3000`), no
> dentro del laboratorio: el appliance Zabbix es una imagen cerrada sin repos de
> Docker y las VMs no tienen salida a Internet. ntopng **no está instalado** y no
> es instalable en este entorno; los datos de tráfico por cliente se obtienen de
> los contadores de pfSense y de dummynet.

### 1.1 Por qué un NOC propio y no Zabbix/Grafana

El diseño original contemplaba Zabbix + Grafana + ntopng en contenedores Docker (`configs/servidores/docker-compose.nms.yml`, que se conserva como alternativa). Durante la implementación se encontró una **restricción del entorno de laboratorio**: las VMs no tienen salida a Internet (el nodo cloud de GNS3 no puentea el tráfico del hipervisor), por lo que **no es posible descargar imágenes Docker** ni instalar paquetes desde repositorios.

Se optó por una **implementación equivalente y funcional** con la biblioteca estándar de Python, que:

- Cumple las **tres vistas obligatorias** del PDF.
- Consulta el estado **real** del laboratorio (ping ICMP, puertos TCP, ARP).
- No requiere Internet ni instalaciones.
- Queda versionada en Git y es reproducible.

> **Ventaja académica:** el NOC es código legible y auditable, no una caja negra de terceros. La arquitectura de monitoreo (polling, umbrales, alertas, dashboards) se demuestra igual.

## 1.2 NOC real: Zabbix 7.0.32 LTS sobre SRV-NMS (VLAN 30)

Además del NOC ligero en Python (que se conserva como complemento sin dependencias),
el laboratorio desplegó **Zabbix 7.0.32 LTS** como plataforma real de monitoreo,
sobre el *appliance* oficial (Rocky Linux 8.10) que corre en **SRV-NMS 10.10.30.10**.

| Componente | Versión / detalle |
|---|---|
| Zabbix Server + Web | **7.0.32 LTS** (`apiinfo.version` verificado) |
| Base de datos | MySQL 8 local (`zabbix`, charset utf8mb4) |
| Servidor web | nginx + PHP-FPM, puerto **80** |
| Puertos | 10051 (server), 10050 (agente), **161/UDP** (SNMP) |
| Plantillas enlazadas | `PFSense by SNMP`, `ICMP Ping`, `Linux by Zabbix agent` |
| Hosts monitoreados | **10** (Zabbix server, PFSENSE, SRV-NMS, SRV-SERVICIOS, ISP-A/B/C, C-R01/R02/R03) |
| Items recolectando | **347** en total |
| Triggers configurados | **9** (FCAPS-F y FCAPS-P) |
| Triggers FCAPS | **9** propios + los de plantilla |
| Dashboards propios | **3** (Estado general, Topología, Alertas y métricas) |
| SLA | **SLA WAN 99% mensual** (activo, periodo mensual) |
| Acción de alerta | `SierraNet-NOC-Alertas` → media type `SierraNet-Log` |

### Verificación de recolección (datos reales)

| Host | Métrica | Valor | Estado |
|---|---|---|---|
| PFSENSE 10.10.30.1 | `icmpping` / SNMP | 1 / **OK** | 0 % pérdida, 1.65 ms |
| ISP-A 100.64.10.1 | `icmpping` | 1 | 0 % pérdida, 14.5 ms |
| ISP-B 100.64.20.1 | `icmpping` | 1 | 0 % pérdida, 15.5 ms |
| ISP-C 100.64.30.1 | `icmpping` | 1 | 0 % pérdida, 17.3 ms |
| SRV-NMS 10.10.30.10 | `agent.ping` | 1 | agente OK |

### Incidencia resuelta: pfSense no cargaba NINGUNA regla de pf

Síntoma: `pfctl: Syntax error in config file: pf rules not loaded` y, como
consecuencia, el NMS no alcanzaba al router (100 % pérdida) pese a tener IP y ruta.

Causa raíz: las descripciones de interfaz llevaban separadores (`WAN1-ISP-A`).
pfSense genera entonces reglas del tipo `on $WAN1-ISP-A`, que pf interpreta como
la macro `WAN1` seguida del resto → error de sintaxis → **pf aborta y no carga
ninguna regla**. Se comprobó que el guion bajo (`WAN1_ISP_A`) **tampoco** sirve:
pf define primero la macro más larga y luego trata `WAN1` como indefinida.

Solución aplicada (reproducible en `scripts/pf_recover.sh`):

1. Renombrar a un formato **sin separadores**: `WAN1ISPA`, `WAN2ISPB`, `WAN3ISPC`.
   El renombrado debe hacerse **antes** de `/etc/rc.reload_all`, porque ese script
   reescribe `config.xml` desde la configuración en memoria y deshace el cambio.
2. `rm -f /tmp/config.cache` y `/etc/rc.reload_all` → aplica las IPs de las
   24 interfaces (`em7 = 10.10.30.1/24`, `em6 = 10.10.40.1/24`).
3. `php -f pfrule.php` (desde el ISO) + `/etc/rc.filter_configure_sync` +
   `pfctl -f /tmp/rules.debug` → **228 reglas cargadas, 5 de ZABBIX, 0 errores**.
4. `sysrc bsnmpd_enable=YES` + módulos `pf` y `netgraph` descomentados en
   `/etc/snmpd.config` y comunidad `sierra2026` fijada (por defecto es `$(read)`,
   que queda sin definir). Sin los módulos, ~300 items del template PFSense
   quedan en estado de error.

### Incidencia resuelta: MySQL no arrancaba tras apagón

`mysqld` fallaba con `Error: 17 (File exists)` porque quedaba un socket huérfano
`/var/lib/mysql/mysql.sock`. Solución: `rm -f /var/lib/mysql/mysql.sock` y
`systemctl start mysqld`. Los cuatro servicios quedaron `active`.

### Evidencias

En `Evidencias/zabbix/`: `zbx-vista1-estado.png`, `zbx-vista2-topologia.png`, `zbx-vista3-dashboards.png`, `zbx-hosts.png`,
`zbx-sla.png`, `zbx-triggers.png`, `zbx-latest-data.png`, `zbx-actions.png`,
y las exportaciones objetivas `zbx-api-hosts.json`, `zbx-api-problems.json`,
`zbx-api-triggers-fcaps.json`, `zbx-api-items.json`, `zbx-api-config.json`.

### Limitación conocida (documentada, no ocultada)

Los **10 clientes VPCS** arrancan con IP correcta y pfSense aprende su MAC por
interfaz (`ARP` completo), pero el tráfico de retorno no llega a la VPCS: el
puente UDP de GNS3 mantiene dos procesos `vpcs.exe` por nodo y solo uno es dueño
del socket. C-R01 funcionó en una iteración y dejó de responder tras el reinicio.
Es una limitación del entorno de virtualización, no de la configuración de red.
Los servidores, ISPs y el propio NMS se monitorean con datos reales.

### Incidencia resuelta (2026-11-30): SNMP no escuchaba aunque bsnmpd corría

**Síntoma.** Zabbix reportaba `cannot retrieve OID ... from [[10.10.30.1]:161]:
timed out`. En el router, `pgrep bsnmpd` **sí** encontraba el proceso, así que
parecía un problema de red o de ACL. No lo era.

**Causa raíz, en dos capas.**

1. `<snmpd>` del `config.xml` no tenía `<bindip>`. pfSense abre UDP/161 solo si
   ese campo existe (`up.inc:4039-4043` migra el viejo `bindlan` a `bindip`), y
   su valor es el **nombre lógico** de la interfaz (`lan`), no una IP.
2. Aun con `<bindip>`, el archivo efectivo `/var/etc/snmpd.conf` seguía sin la
   línea que abre el socket de red. Tenía únicamente
   `begemotSnmpdLocalPortStatus."/var/run/snmpd.sock" = 1` — el socket local,
   que explica por qué el proceso vivía sin escuchar en la red. Faltaba
   `begemotSnmpdPortStatus."<ip>".161 = 1`. Además traía
   `begemotSnmpdCommunityDisable = 1` y `begemotSnmpdCommunityString.0.1 =
   $(read)` (lee de stdin, queda vacía).

**Arreglo.**

- `ESQUEMA.md` §1 declara `SNMP: interfaz de escucha = lan`;
  `gen_pfsense_config.py` la escribe como `<bindip>` y `verificar_todo.py` la
  comprueba (`check_snmp`, 6 tests: sin bindip, bindip con IP, comunidad
  distinta, sin enable, sin sección).
- `scripts/pf_fix_snmp.sh` escribe `/etc/snmpd.conf` completo — puerto,
  comunidad, `CommunityDisable = 0` y los módulos `pf`/`netgraph`/`hostres` — y
  reinicia bsnmpd. Se ejecuta desde un ISO montado, sin teclear en la consola.

**Verificado en vivo.** `sockstat`: `root bsnmpd 88848 7 udp4 *:161 *:*`.
Zabbix: `snmp_available = 1` y `zabbix[host,snmp,available] = 1`; llegan datos
reales (`pfsense.rules.count = 100`, `pfsense.pf.status = 1`,
`pfsense.state.table.count = 12`).

**Reparación de la plantilla.** El LLD `Network interfaces discovery` de
`PFSense by SNMP` estaba guardado como *dependent item* (`type=18`) con
`snmp_oid` vacío y `delay=0`, un valor que la propia API rechaza
(`value must be 0`): por eso **nunca se ejecutó** (`lastclock`, `nextcheck` en
NULL). Se corrigió en la plantilla a SNMP walk (`type=20`) con
`discovery[{#IFDESCR},…,{#IFNAME},…,{#IFALIAS},…]`; `{#SNMPINDEX}` lo añade
Zabbix y **no** debe declararse. Las dependencias del host se regeneraron
desconectando y reconectando la plantilla: los items pasaron de 0 a 21 con dato.

### Incidencia resuelta (2026-11-30, segunda pasada): los walk no ejecutaban

Arriba quedó escrito que los 4 items `*.walk` "no se encolaban" y que
`nextcheck` estaba en `NULL`. **Eso era un diagnóstico falso.** `nextcheck` no
existe en la API de Zabbix 6+: se leía como `None` para todos los items del
sistema, no solo para los walks. Se daba por roto lo que en realidad no se
estaba midiendo.

La causa real eran **dos bugs independientes**.

**Bug 1 — `history='0'` en los cuatro walks.** Un item SNMP `walk[...]` con
`history='0'` **nunca se ejecuta**: el poller lo descarta en silencio. No hay
error, no hay `state=1`, no hay rastro en el log que lo delate; `lastclock` se
queda en `0` y nada más. Por eso el síntoma parecía "solo los walks". Se aisló
con una prueba controlada en el mismo host, mismo `delay=15s`, mismo OID:

| Item | `history` | Resultado a los 30 s |
|---|---|---|
| `_prueba.walk.hist` | `1h` | `lastclock=1796057214`, `.1.3.6.1.2.1.2.2.1.8.1 = INTEGER: 2` |
| `net.if.walk` (heredado) | `0` | `lastclock=0` durante 150 s |

Era herencia de la plantilla. Arreglo: `history=7d` en los cuatro.

**Bug 2 — la regla LLD mezclaba los dos mecanismos de descubrimiento.** Tenía
a la vez:

- `snmp_oid = discovery[{#IFDESCR},OID,{#IFNAME},OID,{#IFALIAS},OID]` — donde
  Zabbix hace el walk y entrega **JSON ya formado**, y
- el preprocesamiento `SNMP walk to JSON` (`type=29`), que espera la salida
  **cruda** del walk para convertirla.

El segundo no puede parsear la salida del primero, de ahí
`Preprocessing failed … 1. Failed: invalid OID format` y `state=1`. La regla
**sí sondeaba y sí traía datos** (se ven `em0`, `em1`… dentro del propio mensaje
de error); lo que fallaba era el paso siguiente. Arreglo: quedarse con el
mecanismo del preprocesamiento, que es el diseño de la plantilla oficial —
`snmp_oid = walk[<los 6 OIDs que el propio preprocesamiento declara>]`.

**Verificado en vivo, laboratorio completo encendido.** Los cuatro walks
ejecutan (`net.if.walk lastclock=1796057477`) y la LLD genera **208 items por
interfaz, 208 con dato**, sobre las 8 interfaces del esquema v2:

| Interfaz | Items | Estado operativo |
|---|---|---|
| `em2(WAN1ISPA)` | 26 | 1 (up) |
| `em3(WAN2ISPB)` | 26 | 1 (up) |
| `em4(WAN3ISPC)` | 26 | 1 (up) |
| `em7(GESTION)` | 26 | 1 (up) |
| `em8()` | 26 | 1 (up) |
| `em8.10(VLAN10RES)` | 26 | 1 (up) |
| `em8.20(VLAN20NEG)` | 26 | 1 (up) |
| `em8.40(VLAN40SRV)` | 26 | 1 (up) |

Es el reparto del esquema v2 (tres WAN, gestión en puerto dedicado, tres VLAN
sobre el tronco), no el del esquema viejo. Arreglo reproducible en
`scripts/zbx_fix_lld.py` (idempotente, con `--check`).

> **Lección para el proyecto.** Los dos bugs compartían una propiedad: fallaban
> **sin error visible**. Un `history=0` no deja rastro y un preprocesamiento que
> recibe el formato equivocado se reporta como "not supported" en un campo que
> es fácil no mirar. Antes de concluir "el servidor no lo encola", hay que
> comprobar que el campo que se está leyendo existe en esta versión de la API.


## 2. Las tres vistas del NOC

### Vista 1 — Estado general de la red

**Endpoint:** `http://10.10.40.10:8081/`

| Panel | Contenido |
|---|---|
| Enlaces WAN | Estado y latencia de ISP-A, ISP-B e ISP-C |
| Servicios | pfSense HTTPS (443), SSH (22), NOC (8081) |
| Disponibilidad | Contadores de WANs arriba, interfaces arriba, alertas |

**Fuente de datos:** `ping` ICMP real + conexiones TCP reales.

### Vista 2 — Mapa de topología

Diagrama ASCII con la jerarquía completa: los 3 proveedores → pfSense → las VLANs → clientes y servidores, con la segmentación visible.

### Vista 3 — Alertas y métricas operativas

| Panel | Contenido |
|---|---|
| Alertas vigentes | Generadas por severidad (CRÍTICA / ALTA / MEDIA) |
| Métricas por interfaz | Estado y dirección IP de las 7 interfaces principales |

**API JSON:** `http://10.10.40.10:8081/api/status` — permite integrar con cualquier otra herramienta.

## 3. Umbrales implementados

| Indicador | Umbral | Severidad |
|---|---|---|
| Enlace WAN sin respuesta | 1 ping fallido | **CRÍTICA** |
| Interfaz del router caída | 1 ping fallido | **ALTA** |
| Servicio no accesible | puerto cerrado | MEDIA |
| Latencia (medida) | se reporta en ms | informativa |

## 4. Aplicación de FCAPS

### 4.1 F — Fault Management

| Paso | Herramienta |
|---|---|
| Detectar fallas | NOC (ping/puertos) + logs de pfSense |
| Identificar origen | Vista 2 (mapa) y contadores por interfaz |
| Aislar el componente | Reglas de firewall / desconexión del enlace |
| Recuperar | Reinicio del nodo, restauración de configuración |
| Registrar | `06-Registro-de-Incidencias.md` |
| Tiempo de recuperación | Campo `t_rec` de cada caso |

### 4.2 C — Configuration Management

| Requisito | Implementación |
|---|---|
| Inventario | `05-SLA-y-Mesa-de-Ayuda.md` §4 + `configs/clientes/reservas.csv` |
| Configuración documentada | `configs/` (pfSense PHP-CLI, cloud-init, composes) |
| Respaldos | `config.xml` en `respaldos/` + `configs/` versionadas |
| Registro de cambios | `bitacoras/cambios.md` + commits Git |
| Control de versiones | Git local, 40+ commits. **La topología (`.gns3`) se versiona desde el 28-nov**; antes estaba en `.gitignore` |
| Procedimiento de cambio | `05-SLA...` §6 |

**Cambio planificado demostrado:** la migración v2 —de los bridges dentro de
pfSense a un switch `SW-CORE` con VLAN 802.1Q reales—, planificada en la
especificación `2026-11-28-arquitectura-v2-design.md` y ejecutada con
`configs/pfsense/pfsense-v2.xml`, con respaldo previo y verificación mediante
`pf_verify_config.py`.

> **Corrección (28-nov-2026).** La versión anterior de este apartado presentaba como
> «cambio planificado» la migración aplicada con `conf2.php`, que hoy está
> **archivado** en `configs/pfsense/retirados/` porque asignaba `10.10.10.1/24` a
> diez interfaces distintas. Además, el proyecto **no tenía ningún `config.xml`
> respaldado**: el requisito de respaldos no estaba cubierto.

### 4.3 A — Accounting Management

| Métrica | Fuente en este laboratorio |
|---|---|
| Consumo por cliente | Reglas de firewall con limiter por IP (`pfctl -vvsr`) |
| Cola y descartes por plan | `dnctl queue show` |
| Tráfico por segmento | Contadores de interfaz en pfSense |
| Utilización de enlaces | `pfctl -si` y estadísticas de interfaz |
| Uso de proveedores | Contadores por gateway (LOADBALANCE) |

> En la arquitectura con Docker, ntopng provee el detalle por cliente. Sin Internet no es instalable; los datos se obtienen de los contadores de pfSense.

### 4.4 P — Performance Management

| Indicador | Medido | Valor observado |
|---|---|---|
| Latencia a ISP-A | sí | 0.78–1.31 ms |
| Latencia a ISP-B | sí | 1.25–1.33 ms |
| Latencia a ISP-C | sí | 1.05–1.21 ms |
| Pérdida de paquetes | sí | 0 % en los 3 enlaces |
| Disponibilidad | sí | 3/3 WANs arriba |
| Tiempo de recuperación (failover) | sí | < 5 s |

### 4.5 S — Security Management

| Requisito | Implementación |
|---|---|
| Segmentación | VLAN 10/20/40 sobre tronco + zona de gestión en `em7` |
| Control de acceso | Reglas por interfaz |
| Firewall / ACL | pfSense `pf` (verificado: `Blocked: 0`, `match: 1508`) |
| Protección de administración | SSH solo desde VLAN de gestión |
| Registro de eventos | Logs de pfSense + bitácoras |
| Incidente simulado | Caso 10 (`06-Registro-de-Incidencias.md`) |

## 5. Evidencias del NOC (tomadas en vivo)

| Evidencia | Archivo |
|---|---|
| **Dashboard operativo: 3/3 WANs, 11/11 interfaces, 0 alertas** | `Evidencias/dashboards/noc-dashboard.png` |
| **Vista 3 con falla: ISP-A caído, alertas CRÍTICA + ALTA, 2/3 WANs** | `Evidencias/dashboards/noc-alertas.png` |
| API JSON con datos reales | `Evidencias/dashboards/noc-api.json` |
| NOC en ejecución (PID 940, puerto 8081) | `Evidencias/capturas/servidores/NOC-FINAL-ONLINE.png` |
| Peticiones HTTP reales al NOC | `Evidencias/capturas/servidores/DIAG-NOC.png` |
| Diagnóstico con conectividad OK a pfSense, VLAN 30, ISP-A y 8.8.8.8 | `Evidencias/capturas/servidores/DIAG-FINAL.png` |
| Código fuente | `configs/servidores/noc.py` |
| Diagnóstico del sistema | `configs/servidores/diag.py` |

### 5.1 Datos reales verificados desde SRV-SERVICIOS

| Destino | Resultado |
|---|---|
| `10.10.40.1` (pfSense, SERVICIOS) | **OK** |
| `10.10.30.1` (VLAN de gestión) | **OK** |
| `100.64.10.1` (ISP-A) | **OK** |
| `8.8.8.8` (Internet) | **OK** |
| `127.0.0.1:8081` (NOC) | **abierto** |

> El servidor de servicios alcanza la LAN, la VLAN de gestión, el proveedor y **la salida a Internet** a través del NAT de pfSense. Es la prueba end-to-end del camino completo de un cliente.

## 6. Operación

```bash
# Iniciar el NOC
sudo python3 /opt/noc/noc.py &

# Ver estado en JSON
curl -s http://localhost:8081/api/status | python3 -m json.tool

# Diagnóstico completo del laboratorio
sudo python3 /opt/noc/diag.py
```

## 7. Limitaciones del entorno registradas

1. **VMs sin salida a Internet:** el nodo cloud de GNS3 no puentea bidireccionalmente al hipervisor. No impide operar la red interna ni el NOC; impide instalar paquetes externos.
2. **RAM del host:** 16 GB compartidos con el sistema operativo; se opera con RAM reducida por nodo y arranque por tandas (`scripts/tandas.py`).
3. **VLAN 802.1Q:** la implementación anterior **no tenía VLANs** (`$config['vlans']`
   vacío); usaba bridges sobre 12 adaptadores. La v2 implementa VLAN 10/20/40 reales
   sobre un tronco hacia `SW-CORE`, y la zona de gestión en un puerto dedicado.

Estas limitaciones están documentadas con transparencia en el `07-Resumen-Final.md`.
