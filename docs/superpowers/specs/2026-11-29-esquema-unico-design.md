# SierraNet — esquema único, verificable y sin esquemas paralelos

> **Fecha:** 29 de noviembre de 2026
> **Estado:** aprobado por el autor
> **Sustituye como referencia operativa a:** `2026-11-28-arquitectura-v2-design.md`
> **Motivo:** el proyecto tiene cuatro documentos que se contradicen, dos caminos de
> configuración de pfSense y scripts de tres esquemas distintos conviviendo. La IA de
> desarrollo elige una fuente distinta en cada sesión y por eso cada intento concluye
> algo diferente.

---

## 1. Problema

En la auditoría del 29-nov se verificaron veinte defectos. Ninguno es de concepto: el
diseño v2 es correcto. Todos vienen de que **la verdad está repartida**:

| Fuente | Qué dice | Contradice a |
|---|---|---|
| `docs/MAESTRO-direccionamiento.md` | troncal `em8`, gestión sin VLAN, 12 VPCS | — (es el más reciente) |
| `specs/2026-11-28-arquitectura-v2-design.md` | lo mismo en lo esencial | al MAESTRO en dos puntos |
| `specs/2026-11-26-sierranet-isp-design.md` | bridges, VLAN 30/50, `em1`, ntopng | a todos |
| `plans/2026-11-26-…-implementation.md` | lo mismo que la spec v1 | a todos |
| `configs/ipam.json` | puertos `em8`–`em19`, `opt3 (bridge0)` | al `.gns3` real |
| `docs/inventario.md` | 4 428 MB, 15 hosts | a la medición real (4 416, 10) |
| `ESTADO-Y-REANUDACION.md` | «detenido y limpio» | a la realidad (5 QEMU arriba) |

A eso se suman **dos implementaciones de la configuración de pfSense** que divergen
(`gen_pfsense_config.py` escribe bien las VLANs y mal el gateway; `pfsense-v2.php` al
contrario) y **tres validadores que dan VERDE sobre cosas rotas**.

## 2. Objetivo

Que exista **una sola verdad**, que esa verdad sea legible por una persona y consumible
por un script, y que **ninguna configuración se aplique sin una verificación que la
respalde**.

**Criterio de éxito:** la IA de desarrollo puede ejecutar el orden de trabajo sin tomar
ninguna decisión de diseño, y cada paso tiene una comprobación automática que responde
VERDE o ROJO con el motivo.

**Fuera de alcance de esta spec:** el contenido final de los documentos 00-07. Se
reescriben al final del proceso, tomando las cifras del esquema.

## 3. Decisiones aprobadas

| ID | Decisión | Por qué |
|---|---|---|
| E1 | **`ESQUEMA.md` es la única fuente de verdad** | Legible por el jurado y por la IA |
| E2 | **`esquema.json` se deriva del `.md`**, nunca se edita a mano | Los generadores necesitan datos, no Markdown |
| E3 | **Un solo camino de configuración: generar `config.xml`** | Los dos caminos divergentes son la causa raíz |
| E4 | **Un comando único de verificación** | Los validadores actuales dan falsos VERDE |
| E5 | **La topología GNS3 se congela** | Ya arranca y el recableado es correcto; tocarla arriesga los qcow2 |
| E6 | **Los documentos 00-07 se reescriben al final**, desde la verdad | Ningún documento puede contradecir a otro si todos salen del mismo sitio |
| E7 | **Los esquemas viejos se archivan, no se dejan sueltos** | Un archivo con «Plan» en el nombre y fecha cercana confunde |
| E8 | **Grafana al puerto 30001** | El 3000 lo ocupa Three.js DevTools |
| E9 | **Rangos de puertos de GNS3 a 40000-49000** | Los actuales chocan con NVIDIA, svchost y AuraWallpaper |
| E10 | **La IP de servicios de SRV-SERVICIOS va en `ens4`**, no en `ens3` | `ens3` es el adaptador 0, que va a MGMT-HOST |

## 4. Arquitectura del esquema

### 4.1 Los tres artefactos

```
ESQUEMA.md          la verdad legible. Única fuente. Se edita a mano.
    │
    │ scripts/esquema_a_json.py   (determinista, sin red)
    ▼
esquema.json        la verdad mecánica. NUNCA se edita a mano.
    │
    ├──► gns3/projects/…/SierraNet-ISP.gns3      (no se genera: se COMPARA)
    ├──► configs/pfsense/pfsense-v2.xml          (generador)
    ├──► configs/cloudinit/*.yaml                (generador)
    ├──► configs/clientes/reservas.csv           (generador)
    └──► docs 00-07                              (se escriben al final, leyéndolo)
```

### 4.2 Qué contiene `ESQUEMA.md`

Siete tablas, y nada más. Si un dato no está en una de ellas, no existe para el
proyecto.

1. **Identificadores**: uuid del proyecto GNS3, API, dominio interno, puertos del host
   reservados, credenciales.
2. **Subredes**: zona, VLAN, CIDR, gateway, interfaz lógica de pfSense, interfaz física.
3. **Nodos**: nombre, tipo, vCPU, RAM, adaptadores, MAC, enlaces.
4. **Puertos del switch**: puerto, modo, VLAN, nodo conectado.
5. **Clientes**: host, IP, MAC, plan, limiter, puerto del switch, VLAN.
6. **Limitadores**: nombre, tasa, cola, clientes.
7. **Reglas de firewall**: orden exacto, interfaz, acción, proto, origen, destino.

### 4.3 Regla del gateway

El `<gateway>` de una interfaz de pfSense debe ser el **nombre** del `gateway_item`
(`GW_ISPA`), nunca la IP. `get_interface_gateway()` (gwlb.inc:1563-1569) compara
`$gateway['name'] == $gwcfg['gateway']`; con una IP no lo encuentra y no se instala la
ruta por defecto. El `ESQUEMA.md` escribe el nombre en la columna «gateway» y la IP en
una columna aparte («IP del gateway»), para que no se puedan confundir.

### 4.4 Regla del limiter

`<dnshaper>` contiene **un `<queue>` por limiter**, con `<name>` directo dentro. **No**
lleva `<pipe>` anidado. `read_dummynet_config()` (shaper.inc:5409-5440) recorre
`$config['dnshaper']['queue']` y descarta el elemento con `if (empty($conf['name']))`.

### 4.5 Regla de la VLAN

`<vlans><vlan><if>` es la interfaz **padre física** (`em8`); `<vlanif>` es el nombre
resultante (`em8.10`); y `<interfaces><vlan10><if>` es `em8.10`. Lo confirma
`vlan_edit.php:145-153` y `vlan_interfaces()` en `interfaces.inc:267-273`.

## 5. Orden de escritura

No invertible. Cada paso verifica el anterior.

| # | Paso | Herramienta | Comprobación |
|---|---|---|---|
| 1 | Escribir o corregir `ESQUEMA.md` | a mano | revisión humana |
| 2 | Generar `esquema.json` | `esquema_a_json.py` | `verificar_todo.py` comprueba que no diverjan |
| 3 | Comparar el `.gns3` con el esquema | (lectura) | 21 nodos, 22 enlaces, MACs y VLANs |
| 4 | Generar el `config.xml` | `gen_pfsense_config.py` | `pf_verificar_antes.py` |
| 5 | Generar cloud-init y seed ISOs | `seed_iso.py` | `verificar_todo.py` |
| 6 | Aplicar al router | `pf_apply_config.py` | md5 en pantalla antes del `cp`; después, en vivo |
| 7 | Verificar el router en marcha | `verificar_todo.py --vivo` | VLANs, ruta por defecto, pipes |
| 8 | Reescribir 00-07 | a mano, leyendo `esquema.json` | cifras idénticas al JSON |

**Prohibición explícita:** ningún paso posterior al 1 puede cambiar un valor. Si algo
está mal, se corrige en `ESQUEMA.md` y se vuelve al paso 2. Editar el `config.xml` a
mano, o el `.gns3`, rompe la cadena.

## 6. El comando único de verificación

```
python scripts/verificar_todo.py            # estático
python scripts/verificar_todo.py --vivo     # además, contra el router en marcha
```

Devuelve `VERDE` (código 0) o `ROJO` (código 1) y lista cada fallo con el archivo y la
línea del `ESQUEMA.md` que lo respalda.

### 6.1 Comprobaciones estáticas

| # | Comprueba | Fuente |
|---|---|---|
| 1 | `esquema.json` coincide con lo que produce `ESQUEMA.md` | md5 del `.md` |
| 2 | El `.gns3` tiene los nodos, enlaces y MACs del esquema | esquema §3 |
| 3 | Cada puerto del switch tiene la VLAN del esquema | esquema §4 |
| 4 | El `config.xml` no tiene ninguna IP ni MAC que no esté en el esquema | esquema §2, §5 |
| 5 | Las WAN llevan nombre de gateway y existe `<defaultgw4>` | esquema §2 |
| 6 | Los `dnshaper` tienen un `<queue>` por limiter, sin `<pipe>` | esquema §6 |
| 7 | Ninguna dirección estática cae dentro de un rango DHCP | esquema §2 |
| 8 | Los md5 de las imágenes coinciden con el `.gns3` | — |
| 9 | El puerto de Grafana (30001), NOC (8081) y Zabbix (28080) están libres o con el proceso correcto | esquema §1 |
| 10 | Ningún script de Windows usa `ping -c` | — |

### 6.2 Comprobaciones en vivo (`--vivo`)

| # | Comprueba |
|---|---|
| 11 | `ifconfig` muestra las tres VLAN con su IP |
| 12 | `netstat -rn` muestra una ruta `default` |
| 13 | `dnctl pipe show` lista los cuatro pipes |
| 14 | Las reglas cargadas son más de cien |
| 15 | Los doce clientes responden a ping |

## 7. Qué se archiva y qué se conserva

### 7.1 Se archiva en `docs/retirados/`

| Archivo | Nota que se le pone |
|---|---|
| `specs/2026-11-26-sierranet-isp-design.md` | «Sustituido por el esquema del 29-nov» |
| `plans/2026-11-26-…-implementation.md` | «Sustituido por el esquema del 29-nov» |
| `configs/pfsense/config-v2.xml` | «Salida intermedia; la buena es `pfsense-v2.xml`» |

### 7.2 Se archiva en `configs/pfsense/retirados/`

`pfsense-v2.php`, `conf.php`, `conf-zabbix.php`, `pfrule.php`, `ff.php`, `apply.php`,
`filter_sync.php`, `filtersync.php`, `ipdump.php`.

Motivo: todos escriben con interfaces o formato del esquema v1. `conf.php` monta las
VLANs sobre `em1` y llama `write_config()`: si alguien lo ejecuta «para arreglar algo»,
sobrescribe la configuración buena.

### 7.3 Se archiva en `scripts/retirados/`

Los 64 `t_*.py`, `pf_sh.py`, `serial_console.py`, `telnet_console.py`.

Motivo: los `t_*.py` son sentencias sueltas sin `main()`; los otros tres asumen consola
telnet y el nodo es VNC.

**Comprobado antes de archivar:** ninguno de los tres lo importa otro script.
`canal.py` —que sí se conserva— solo lo usan los `t_*.py` (que se van) y
`pf_apply_config.py` y `pf_comparar_config.py` (que se quedan). No queda ninguna
dependencia rota.

### 7.4 Se conserva y se corrige

| Script | Corrección |
|---|---|
| `gen_pfsense_config.py` | gateway por nombre; quitar `filter_rules`; rango DHCP fuera de las reservas |
| `pf_verificar_antes.py` | comprobar que el gateway de cada WAN es un nombre declarado |
| `pf_verify_config.py` | igual, y comprobar `<defaultgw4>` |
| `noc.py` | `ping -n` de Windows; interfaces de la v2; IP de pfSense correcta |
| `boot_noc.sh` | arrancar las cinco tandas en orden, no solo algunas |
| `clients.py` | tratar C-N01/C-N02 como VPCS, no como Alpine |
| `nms_nic.py` | documentar que el guest debe subir `eth1` |
| `tandas.py` | sin cambios |

## 8. Cambios de valor aprobados

| Qué | Antes | Después | Motivo |
|---|---|---|---|
| Grafana | 3000 | **30001** | Three.js DevTools ocupa el 3000 |
| Consolas GNS3 (TCP) | 5000-10000 | **40000-45000** | NVIDIA, svchost y AuraWallpaper ocupan huecos dentro del rango |
| Enlaces GNS3 (UDP) | 10000-20000 | **45000-49000** | Ídem |
| Gemini Web2API | 8083 | sin cambio | Fuera de los rangos nuevos |

El cambio de rangos de GNS3 exige **cerrar y reabrir el proyecto** para que el servidor
reasigne los puertos. Los puertos de consola cambiarán una vez y luego quedarán estables.

### 8.1 Por qué el gateway se guarda como nombre y como IP

La tabla de subredes lleva **dos columnas distintas**: «gateway (nombre)» para pfSense y
«IP del gateway» para el ISP. El generador lee la primera para `<interfaces><gw>` y la
segunda para `<gateways><gateway_item><gateway>`. Tenerlas separadas impide el error que
hoy tiene el XML, donde ambas están mezcladas.

### 8.2 Cómo se detecta que el `.gns3` cambió a espaldas del esquema

`verificar_todo.py` calcula el md5 del `.gns3` y lo guarda en `esquema.json` como
`gns3_md5`. Si alguien mueve un cable desde la interfaz de GNS3, el md5 cambia y el
validador da ROJO con el mensaje «el .gns3 cambió: revisa si el cambio debe ir al
ESQUEMA.md». Así la topología congelada sigue siendo verificable: no se regenera, pero
tampoco puede desviarse en silencio.

## 9. Criterios de aceptación

1. `verificar_todo.py` devuelve `VERDE` en estático.
2. `verificar_todo.py --vivo` devuelve `VERDE` con el laboratorio arrancado.
3. Existe **un solo** `config.xml` aplicable y **un solo** generador.
4. Ningún archivo de `docs/`, `configs/` ni `scripts/` describe un esquema distinto del
   vigente: los viejos están en `retirados/` con su nota.
5. Los diez criterios de la spec v2 se cumplen, cada uno con su evidencia capturada.
6. Los documentos 00-07 no contienen ninguna cifra que no salga de `esquema.json`.

## 10. Riesgos

| Riesgo | Prob. | Mitigación |
|---|---|---|
| El cambio de rangos de GNS3 deja nodos sin consola | Media | Cerrar el proyecto antes de cambiar el `.ini`; reabrir y comprobar el puerto de cada nodo |
| Al archivar `pfsense-v2.php` se pierde el único PHP que escribía bien el gateway | Baja | La corrección va al generador de XML, que es el camino único |
| Congelar el `.gns3` deja una MAC o un enlace mal y no se detecta | Media | La comprobación 2 del validador lo detecta antes de aplicar nada |
| `ens4` no es el nombre real en Ubuntu 24.04 | Media | Comprobar con `ip -br link` dentro de la VM antes de dar el paso por bueno |

## 11. Lo que esta spec no cubre

- El contenido redactado de los documentos 00-07 (solo su origen y sus cifras).
- La presentación y el guion de demo.
- Cualquier cambio en la topología, que está congelada.
