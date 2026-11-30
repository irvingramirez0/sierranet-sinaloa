# SierraNet — MAESTRO de direccionamiento (selección histórica)

> **Retirado el 2026-11-29.** Sustituido por `ESQUEMA.md` en la raíz del proyecto.
>
> **Esto es una selección, no una copia completa.** El MAESTRO original tenía 398
> líneas y nunca estuvo versionado en git; se perdió al sobrescribirse con el
> puntero. Aquí se conservan las secciones que no se pueden reconstruir a partir
> de `ESQUEMA.md`: el **porqué** de cada decisión de diseño y las lecciones de la
> consola. Los números de sección saltan porque solo están las recuperadas.
>
> **No lo uses como referencia de valores.** Tiene dos errores que motivaron su
> retirada: el formato de los limiters (`<queue><pipe>`, que es incorrecto) y la
> afirmación de que `write_config()` está roto en pfSense 2.7.2 (no es cierto:
> no llama a `pfSense_clear_globals()`).

---

## 0. Por qué existía este documento

El proyecto sufrió incongruencias por tener los datos repartidos: `noc.py`
apuntaba a `10.10.40.1` cuando pfSense está en `10.10.30.1`, los `descr` llevaban
guiones que rompían `pfctl`, `ipam.json` decía una cosa y el `.gns3` otra.
Este documento concentraba lo asignado a cada elemento.

Regla de oro: **un identificador, un dueño**.

## 2. Por qué la gestión no es una VLAN

Cuelga de un puerto físico dedicado de pfSense (`em7`). Si el switch o el tronco
fallan, el NMS sigue viendo el router y puede reportar la falla. Es el caso
FCAPS «falla de un dispositivo».

## 11. Decisiones de diseño y su porqué

| Decisión | Por qué |
|---|---|
| Switch nativo en vez de bridges | Los bridges dentro de pfSense necesitan nombres lógicos, se crean vacíos sin error, y obligan a 24 adaptadores. Un switch real separa L2 de L3. |
| NMS en puerto dedicado (`em7`) | Si el switch cae, el monitoreo sobrevive y puede reportar la falla. Sin esto, el caso FCAPS «falla de dispositivo» no se puede demostrar. |
| Limiter por cliente, no por segmento | Permite demostrar «cliente con consumo elevado» capando a uno solo. |
| Grafana en el host | El appliance Zabbix es una imagen cerrada sin repos Docker; además no consume RAM del laboratorio. |
| `config.xml` generado en el host | La configuración por PHP dentro del router es frágil. Generar el XML completo en el host y copiarlo elimina esa clase de errores. |
| VPCS con IP fija | VPCS 0.6.2 no acepta MAC por script; la reserva DHCP se declara igual y la IP fija es el mecanismo efectivo. |

## 12. Lecciones aprendidas (no repetir)

### 12.1 Los cuatro bugs reales del `config.xml` (2026-11-29)

Verificados leyendo el código de pfSense 2.7.2, no supuestos:

| # | Síntoma | Causa real (línea) | Forma correcta |
|---|---|---|---|
| 1 | VLANs creadas como `vlan10.10` con `parent <none>` | `vlan_interface()` devuelve `"{if}.{tag}"` (interfaces.inc:272). `<vlans><vlan><if>` es el **padre físico** | `<if>em8</if><tag>10</tag><vlanif>em8.10</vlanif>`; el assignment usa `<if>em8.10</if>` |
| 2 | `rc.reload_all` aborta con *"Argument #2 ($string) must be of type string, array given"* | `<gateway_group><item>` se lee con `explode("\|", $item)` (gwlb.inc:1274) | `<item>GW_ISPA\|1\|</item>` como **texto**, no como bloque |
| 3 | Limiters que no existen | `defaultqueue`/`ackqueue` son **ALTQ** (filter.inc:3629) | **Corregido en `ESQUEMA.md`**: un `<queue>` por limiter con `<name>` directo, sin `<pipe>` anidado |
| 4 | Interfaz con IP en el XML pero sin IP en el router | `interface_configure()` hace `return` sin `<enable/>` (interfaces.inc:3994) | `<enable></enable>` y `<subnet>24</subnet>` |

### 12.2 La consola

1. **`$config` es un escalar `""` en secciones vacías.** `<vlans></vlans>` se lee
   como cadena, no como array. Escribir sobre ella aborta el script.
2. **El shell del root es `csh`, no `sh`.** `cmd >/tmp/f 2>&1` produce
   *"Ambiguous output redirect"*. `/etc/rc.reload_all` no está en el PATH.
3. **El eco de la consola VGA trunca las líneas largas** (~40 caracteres) y
   `sendkey` pierde pulsaciones a menos de ~0.5 s/tecla. Los comandos deben ser
   **cortos** y lentos. Ver `scripts/canal.py`.
4. **La consola VNC de GNS3 se desincroniza.** Usar `screendump` del monitor
   QEMU y leer la imagen; no OCR.
5. **`eject` falla en silencio.** Si el ISO está montado dentro del invitado, el
   `eject -f` no libera el archivo y el siguiente `change` carga el ISO viejo.
   Verificar con `info block` y con `ls` dentro del invitado.
6. **La distribución de teclado del invitado es la española.** En español
   `-` es la tecla sin shift y `_` es shift-minus; `/` es `slash` (no shift-7,
   que produce `&`). Ver `scripts/qemu_key.py`.
7. **Los VPCS sí hablan telnet** por su puerto de consola. **pfSense no**: su
   puerto es VNC aunque el `.gns3` diga `console_type: telnet`.
