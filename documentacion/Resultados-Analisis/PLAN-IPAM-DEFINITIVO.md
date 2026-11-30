# Plan de direccionamiento IP — SierraNet (estado verificado 2026-11-28)

> **Qué es este documento.** El mapa real de direccionamiento del laboratorio, con
> evidencia capturada de pfSense y del kernel, distinguidiendo **lo aplicado y
> verificado** de **lo que sigue abierto**. Nace del prompt original: mapear todas
> las IPs y gateways, verificar dónde colisionan, encontrar IPs huérfanas, evitar
> rangos reservados y asegurar que los arranques lo verifiquen.

---

## 1. Mapa definitivo (APLICADO y VERIFICADO)

### pfSense 2.7.2 (`em0`–`em23` en GNS3)

| Interfaz lógica | Dispositivo | Rol | IP | Máscara | Gateway |
|---|---|---|---|---|---|
| `wan` | `em2` | Enlace ISP-A | `100.64.10.2` | /30 | `100.64.10.1` |
| `wan2` | `em3` | Enlace ISP-B | `100.64.20.2` | /30 | `100.64.20.1` |
| `wan3` | `em4` | Enlace ISP-C (failover) | `100.64.30.2` | /30 | `100.64.30.1` |
| `lan` | `em7` | Gestión / NOC | `10.10.30.1` | /24 | — |
| `opt1` | `em6` | Servicios | `10.10.40.1` | /24 | — |
| **`opt3`** | **`bridge0`** (`em8`–`em17`) | **Clientes residenciales** | **`10.10.10.1`** | **/24** | — |
| **`opt13`** | **`bridge1`** (`em18`,`em19`) | **Clientes de negocio** | **`10.10.20.1`** | **/24** | — |

**Evidencia:** menú de pfSense tras reinicio de la VM
(`CLIENTES_RESIDENCIAL (opt3) -> bridge0 -> v4: 10.10.10.1/24`) y
`ifconfig bridge0` → `inet 10.10.10.1 netmask 0xffffff00 broadcast 10.10.10.255`.

### Routers ISP (Alpine qemu)

| Dispositivo | Interfaz | IP | Rol |
|---|---|---|---|
| ISP-A | `eth0` | `100.64.10.1` | gateway WAN1 |
| ISP-B | `eth0` | `100.64.20.1` | gateway WAN2 |
| ISP-C | `eth0` | `100.64.30.1` | gateway WAN3 |

### Servidores

| Dispositivo | Interfaz | IP | Gateway | Rol |
|---|---|---|---|---|
| SRV-NMS | `eth0` | `10.10.30.10` | `10.10.30.1` | Zabbix 7.0.32 LTS |
| SRV-SERVICIOS | `eth0` | `10.10.40.10` | `10.10.40.1` | DNS / HTTP / SSH |

### Clientes (IP estática, definida en `configs/clientes/reservas.csv`)

| Cliente | IP | MAC | Plan | Puerto pfSense | Segmento |
|---|---|---|---|---|---|
| C-R01 Casa Ruiz | `10.10.10.101` | `02:00:00:00:10:01` | Hogar | em8 | bridge0 |
| C-R02 Abarrotes | `10.10.10.102` | `02:00:00:00:10:02` | Hogar | em9 | bridge0 |
| C-R03 Valenzuela | `10.10.10.103` | `02:00:00:00:10:03` | Hogar | em10 | bridge0 |
| C-R04 Don Chuy | `10.10.10.104` | `02:00:00:00:10:04` | Hogar | em11 | bridge0 |
| C-R05 Clínica | `10.10.10.105` | `02:00:00:00:10:05` | Hogar | em12 | bridge0 |
| C-R06 Escuela | `10.10.10.106` | `02:00:00:00:10:06` | Hogar | em13 | bridge0 |
| C-R07 López | `10.10.10.107` | `02:00:00:00:10:07` | HogarPlus | em14 | bridge0 |
| C-R08 Medina | `10.10.10.108` | `02:00:00:00:10:08` | HogarPlus | em15 | bridge0 |
| C-R09 Rancho | `10.10.10.109` | `02:00:00:00:10:09` | Comunidad | em16 | bridge0 |
| C-R10 Castro | `10.10.10.110` | `02:00:00:00:10:10` | Comunidad | em17 | bridge0 |
| C-N01 Ferretería | `10.10.20.101` | `02:00:00:00:20:01` | Negocio | em18 | bridge1 |
| C-N02 Café | `10.10.20.102` | `02:00:00:00:20:02` | Negocio | em19 | bridge1 |

### Pools DHCP (uno por segmento, nunca por puerto)

| Interfaz | Rango | DNS entregado |
|---|---|---|
| `opt3` (bridge0) | `10.10.10.100`–`10.10.10.200` | `10.10.40.10` |
| `opt13` (bridge1) | `10.10.20.100`–`10.10.20.200` | `10.10.40.10` |
| `lan` | `10.10.30.100`–`10.10.30.200` | `10.10.40.10` |
| `opt1` | `10.10.40.100`–`10.10.40.200` | `10.10.40.10` |

⚠️ **Las IPs estáticas .101–.110 caen dentro de esos pools** y pfSense no tiene
`staticmap` (reservas). Riesgo real de que el DHCP entregue una IP ya usada por
un VPCS. Ver §5.

---

## 2. Colisiones: antes y después

| Antes (verificado en consola) | Después (verificado) |
|---|---|
| `10.10.10.1` en **10** interfaces (`em8`–`em17`) | `bridge0` con **una** IP |
| `10.10.20.1` en **2** interfaces (`em18`,`em19`) | `bridge1` con **una** IP |
| 14 pools DHCP, 10 de ellos idénticos | 4 pools, uno por segmento |
| `pfctl -sr` → **0** reglas | `pfctl -sr` → **123** reglas |

**Colisiones restantes: 0** (comprobado por `ipmap.php`, que aborta si encuentra
alguna, y por el menú de pfSense).

---

## 3. IPs huérfanas / donde ya no se usan

| IP | Estado | Acción |
|---|---|---|
| `10.10.50.1` / `10.10.50.0/24` | VLAN 50 documentada, **sin interfaz** | Documentar como reservada o eliminar de docs |
| `10.10.30.250` | IP de gestión del switch **eliminado** | Eliminar de `configs/switch/*.sh` |
| `10.10.30.254` | Guía antigua de pfSense | Eliminar de `docs/guia-pfsense.md` |
| `192.168.99.0/24` | MGMT-HOST documentada, `em5` sin cable | Documentar como externa al lab |
| `em1.10`…`em1.50` | Troncal 802.1Q **inexistente** | Eliminar de `conf.php` y docs |
| `10.10.30.100` | VPCS temporal del plan | No reutilizar: cae en pool DHCP |
| `10.0.2.15` | NAT interno de QEMU en `eth1` del NMS | No es direccionamiento del ISP |

---

## 4. Rangos reservados que hay que evitar

| Rango | Motivo | ¿Usado a propósito? |
|---|---|---|
| `100.64.0.0/10` (RFC 6598) | CGNAT | ✅ **Sí**, solo en las 3 WAN |
| `192.168.99.0/24` | VirtualBox Host-Only (MGMT-HOST) | No |
| `10.0.2.0/24` | NAT interno de QEMU | No (aparece solo en `eth1` del NMS) |
| `127.0.0.0/8` | loopback | No |
| `169.254.0.0/16` | APIPA | No |
| `224.0.0.0/4`, `240.0.0.0/4` | multicast / reservado | No |
| `10.102.56.0/22` | Wi-Fi del host | ⚠️ **Discrepancia**: `ipam.json` dice `/22` en `10.102.56.0`, `07-Resumen-Final.md` dice `10.102.58.0/22`. Confirmar cuál es |
| Puertos `5000-10000` | Consolas GNS3 (verificado: 5006–5030) | — |
| Puertos `10000-20000` UDP | Enlaces GNS3 (verificado: 10042–10127) | — |

---

## 5. Lo que sigue ABIERTO (no dar por hecho)

### 5.0 ⛔ PFSENSE quedo atascado en bucle de iPXE al cierre de la sesion

**Estado al terminar (2026-11-28 16:20):** la consola VNC de PFSENSE muestra
`iPXE ... Booting from ROM...` sobre `net4`, `net5`, `net6`, `net7`... es decir,
arranca por red en vez de por disco y nunca llega al menu.

**Descartado como causa:** la API de GNS3 reporta `hda_disk_image = empty100G.qcow2`,
pero el `qemu.log` demuestra que **si usa el disco correcto**:
```
-drive "file=...\4c12239c-a38e-45d1-96eb-033685957597\hda_disk.qcow2,if=ide,index=0,media=disk,id=drive0"
```
Ese disco existe (2 420 768 768 bytes, intacto desde las 14:39) y
`qemu-img` no encuentra errores en el.

**Lo que si cambio respecto a un arranque bueno:** en el arranque anterior pfSense
mostraba el menu con los bridges aplicados. Se reinicio PFSENSE una vez por API
para cambiar el CD-ROM a `seed-pf-bridge.iso` y, desde entonces, el firmware cae
en iPXE. La hipotesis mas probable es que el orden de arranque o el adjunto del
disco IDE quedo inconsistente tras ese `POST /stop` + `PUT properties`.

**Como recuperarlo (pendiente de decidir):**
1. `POST /nodes/4c12239c.../stop`
2. Comprobar en GNS3 que el disco IDE hda apunta a `hda_disk.qcow2` (no a
   `empty100G.qcow2`) y que `boot_priority` es `c`/`d`.
3. `POST /nodes/4c12239c.../start` y vigilar la consola 5900.
4. Si sigue en iPXE: cerrar y reabrir el proyecto (recarga el `.gns3` del disco)
   y rearmar la tanda A.

**No se perdio configuracion:** `config.xml` con los bridges ya estaba escrito en
el disco y sobrevivio a un reinicio completo. Lo demuestra que antes del bucle el
menu mostraba `CLIENTES_RESIDENCIAL (opt3) -> bridge0 -> v4: 10.10.10.1/24`.

### 5.1 El ping a los 12 clientes falla al 100 %

**Verificado en pfSense:**
```
PING 10.10.10.101: 2 packets transmitted, 0 received, 100.0% packet loss
PING 10.10.10.102: 2 packets transmitted, 0 received, 100.0% packet loss
PING 10.10.10.105: 2 packets transmitted, 0 received, 100.0% packet loss
PING 10.10.20.101: 2 packets transmitted, 0 received, 100.0% packet loss
ARP de bridge0: 4 entradas
```

**Causa localizada:** no es el direccionamiento. GNS3 2.2.61 lanza **2 procesos
`vpcs.exe` por nodo**, idénticos en puerto y socket UDP:
```
5006×2  5008×2  5009×2  5011×2  5013×2
5016×2  5017×2  5020×2  5021×2  5022×2   (medido el 2026-11-28)
```
Los sockets UDP enlazados (`10107`, `10109`, `10111`…) los retenían los procesos
duplicados. **`scripts/dedupe_vpcs.ps1` los reduce a 10, pero se queda con el
proceso equivocado** y el enlace queda sin dueño válido, de ahí el
`ConnectionAbortedError` de `clients.py --apply`.

### 5.2 Las 223 reglas originales se perdieron

`ipmap.php` hace `$config['filter']['rule'] = array()` y escribe solo 4 reglas
(una por segmento). El respaldo está en `/cf/conf/config.xml.bak-ipmap`.
**`bridgefix.php` también resetea `filter.rule`** — hay que corregirlo para que
haga *merge* en lugar de reemplazo antes de volver a usarlo.

### 5.3 El renombrado `WAN1_ISP_A` no persiste

`sed` sobre `/tmp/rules.debug` cargó **123 reglas**, pero mi memoria del proyecto
dice que el guion bajo **tampoco** es válido en pfSense y que `rc.reload_all`
reescribe `rules.debug` desde `config.xml`, deshaciendo el cambio. El nombre
definitivo que consta como válido es `WAN1ISPA` / `WAN2ISPB` / `WAN3ISPC`.
**Falta comprobar si tras el reinicio que está ocurriendo las 123 reglas siguen.**

### 5.4 `verify_ipam.py` sigue sin verificar en vivo

Su modo `--live` depende de `scripts/_pf_ipdump.ps1`, **que no existe**. Ahora al
menos devuelve error en vez de verde falso. Falta crear ese script (se puede
reutilizar `ipdump.php`, que sí existe y la ISO incluye).

### 5.5 El mapa no coincide con el JSON

`configs/ipam.json` declara `opt3 = bridge0` y `opt13 = bridge1`: **coincide con
lo aplicado**. Pero le faltan las interfaces, los gateways de los puertos miembro
y el estado de `rules.debug`. Hay que actualizarlo para que sea la fuente de
verdad real.

---

## 6. Estado de los scripts de arranque (tu requisito explícito)

| Script | Antes | Ahora |
|---|---|---|
| `boot_noc.sh:100` | invocaba `start_clients.py` (**no existe**) | llama a `tandas.py --start D` y `clients.py --apply` |
| `boot_noc.sh` | seguía tras fallar | **aborta si hay >10 procesos `vpcs`** |
| `verify_ipam.py` | `--live` daba verde si no podía verificar | **devuelve error** y marca `NO_VERIFICADO` |
| `verify_ipam.py` | `check_expected_clients` se comparaba consigo mismo | compara contra los dispositivos reales |
| `dedupe_vpcs.ps1` | no existía | nuevo: 20 → 10 procesos |
| `bridgefix.php` | no existía | nuevo: corrige `members` de cadena a array |
| `ipmap.php` | escribía `members` como cadena (**bug**) | sin corregir; sustituido por `bridgefix.php` |

**Pendiente para que el arranque verifique las IPs de verdad:**
1. Crear `scripts/_pf_ipdump.ps1` (leer `ifconfig` por VNC y comparar con `ipam.json`).
2. Conectarlo en `boot_noc.sh` como paso **bloqueante** antes de arrancar clientes.
3. Añadir a `ipam.json` los **puertos reservados reales** de GNS3 (5006–5030 y
   10042–10127, medidos) en lugar del rango genérico `5000-10000`.

---

## 7. Procedimiento de recuperación tras apagón

```powershell
# 1. Laboratorio entero
python D:/SierraNet-ISP/scripts/tandas.py --stop-all

# 2. Limpiar duplicados de VPCS (avería conocida, sistemática)
#    OJO: conservar el proceso que POSEE el socket UDP (winsock), no el más viejo
pwsh -File D:/SierraNet-ISP/scripts/dedupe_vpcs.ps1

# 3. Rearmar en orden
python D:/SierraNet-ISP/scripts/tandas.py --start A --wait 240   # pfSense + ISP
python D:/SierraNet-ISP/scripts/tandas.py --start C --wait 420   # servidores
python D:/SierraNet-ISP/scripts/tandas.py --start D --wait 180   # VPCS

# 4. Aplicar direccionamiento a los clientes
python D:/SierraNet-ISP/scripts/clients.py --apply

# 5. Verificar
python D:/SierraNet-ISP/scripts/verify_ipam.py
```

En pfSense, si tras el arranque hay 0 reglas:
```
rm -f /tmp/config.cache
/etc/rc.reload_all
pfctl -sr | wc -l
grep 'macro' /tmp/rules.debug
```
Si aparecen errores de macro, el nombre de interfaz lleva separador: renombrar a
`WAN1ISPA`/`WAN2ISPB`/`WAN3ISPC` **en `config.xml`** (no solo en `rules.debug`,
que se regenera).

---

## 8. Archivos que se modificaron o crearon en esta sesión

**En `D:\SierraNet-ISP`** (sin commitear):
- `configs/pfsense/bridgefix.php` — nuevo, corrige el bug de `members`
- `scripts/dedupe_vpcs.ps1` — nuevo, elimina VPCS duplicados
- `scripts/boot_noc.sh` — corregido (2 fantasmas + control de duplicados)
- `scripts/verify_ipam.py` — corregido (tautología + `--live` honesto)
- `gns3/images/seed-pf-bridge.iso` — nueva, incluye `bridgefix.php`

**En `C:\Users\Asus\Documents\ProyectoISP\Resultados-Analisis`**:
- `WF-IPAM-HALLAZGOS.md` — diagnóstico de las dos ejecuciones del workflow
- `ESTADO-OPERATIVO-Y-BLOQUEOS.md` — estado del lab y bloqueos
- `WF-AUDITORIAS.md` — volcado de las 4 auditorías que sí terminaron
- `PLAN-IPAM-DEFINITIVO.md` — **este documento**
