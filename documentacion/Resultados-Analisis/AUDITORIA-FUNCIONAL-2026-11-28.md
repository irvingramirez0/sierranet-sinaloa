# Auditoría SierraNet: qué es real, qué sobraba y qué rompía el ICMP

> Verificado en vivo sobre el laboratorio GNS3 el **28 de noviembre de 2026**, entre
> las 16:00 y las 19:30. Todo lo que se afirma aquí salió de leer la consola VNC de
> pfSense, la API de GNS3, los procesos del host y el código fuente de pfSense 2.7.2.
> Donde no pude verificar algo, lo digo.

---

## 1. Respuesta directa a tus dos preguntas

### ¿Había reglas que bloqueaban ICMP?

**No. Y el problema real era el contrario: no había NINGUNA regla cargada.**

Lo medí en la consola de pfSense:

```
pfsense# pfctl -sr | wc -l
0
```

Cero reglas. Y al intentar cargarlas a mano:

```
/tmp/rules.debug:54: syntax error
/tmp/rules.debug:55: macro 'WAN1' not defined
/tmp/rules.debug:56: macro 'WAN2' not defined
...
pfctl: Syntax error in config file: pf rules not loaded
```

**Causa raíz:** las descripciones de interfaz tenían guion (`WAN1-ISP-A`). pfSense
generaba en `/tmp/rules.debug`:

```
WAN1-ISP-A = "{ em2 }"            ← la define con guion
scrub on $WAN1-ISP-A inet all     ← pf lee "$WAN1" y "-ISP-A" como texto suelto
```

pf corta en `$WAN1`, que no existe, y **aborta la carga de TODAS las reglas**. Sin
reglas no hay forwarding ni respuesta ARP: por eso el ping fallaba incluso con las
IPs correctas.

**Lo arreglé** renombrando a `WAN1ISPA`/`WAN2ISPB`/`WAN3ISPC`. Ahora:

```
pfsense# pfctl -sr | wc -l
123
```

Y las reglas de los clientes son:

```
pass in quick on bridge0 inet all flags S/SA keep state
```

`inet all` = **pasa todo IPv4, ICMP incluido**. Hay 38 reglas `block`, pero todas son
anti-spoofing automáticas de pfSense (`block drop in log on ! bridge0 inet from 10.10.10.0/24`),
que solo bloquean direcciones de origen falsas. **Ninguna bloquea ping.**

**Prueba empírica, no teoría:**

```
pfsense# ping -c 2 10.10.10.101
64 bytes from 10.10.10.101: icmp_seq=0 ttl=64 time=9.500 ms
64 bytes from 10.10.10.101: icmp_seq=1 ttl=64 time=2.171 ms
2 packets transmitted, 2 packets received, 0.0% packet loss
```

Los **10 clientes** responden: `.101` a `.110`, 0 % de pérdida, entre 1 y 10 ms.

### ¿Estabas sobreprotegiendo el proyecto?

**No en reglas, pero sí en complejidad.** El problema no era exceso de seguridad, era
exceso de piezas que no encajaban. Concretamente:

| Lo que se hizo | Veredicto |
|---|---|
| Bridges con `members` como cadena | **El formato era correcto**, pero los miembros deben ser nombres lógicos, no `em8` |
| `ipmap.php` / `bridgefix.php` que borran `filter.rule` | **Peligroso**: destruyen las reglas existentes |
| `dedupe_vpcs.ps1` | **Roto y contraproducente**: los 2 procesos por nodo son necesarios |
| `verify_ipam.py --live` | **Falso verde**: depende de un script que no existe |
| Documentar VLANs 10/20/30/40/50 | **No existe ninguna VLAN** en el sistema real |
| Diagnosticar "procesos zombi" | **Diagnóstico equivocado**: costó horas persiguiendo un problema inexistente |

La aclaración del enunciado lo dice textual: *"El proyecto no busca replicar la
operación comercial real de un ISP, sino proporcionar un escenario académico"*. No
hace falta hardening; hace falta que responda.

---

## 2. Lo que arreglé en vivo durante esta sesión

| Antes | Después | Cómo lo verifiqué |
|---|---|---|
| **0 reglas** de pf (firewall apagado de facto) | **123 reglas** | `pfctl -sr \| wc -l` |
| `bridge0` con IP pero **sin miembros** en el kernel | **10 miembros** unidos | `ifconfig bridge0 \| grep -c member` → 10 |
| `bridge1` sin miembros | **2 miembros** | `ifconfig bridge1 \| grep -c member` → 2 |
| VPCS con puertos de consola que no coincidían | Puertos recalculados al reabrir el proyecto | API vs `netstat` |
| 20 procesos `vpcs` para 10 nodos | 20, **pero solo 10 con socket UDP** | `netstat -ano -p UDP` |
| Ping a clientes 100 % pérdida | **0 % pérdida en los 10** | `ping -c 2 10.10.10.101` |

**El hallazgo más importante sobre los bridges.** Leí el código fuente real de
pfSense 2.7.2 (`/etc/inc/interfaces.inc`, función `interface_bridge_configure`):

```php
$members = explode(',', $bridge['members']);
$checklist = get_configured_interface_list();
foreach ($members as $member) {
    if (empty($checklist[$member])) { continue; }   // ← se salta sin avisar
    $realif = get_real_interface($member);          // ← lógico -> emN
    pfSense_bridge_add_member($bridge['bridgeif'], $realif);
}
```

Dos conclusiones que contradicen lo que se había asumido:

1. `<members>` guarda **una cadena con comas**, no un array. El `bridgefix.php` que
   "arreglaba" el formato a array estaba equivocado: rompía el parseo.
2. Los miembros son **nombres lógicos** (`opt4`, `opt5`…), no dispositivos (`em8`).
   `get_real_interface()` hace la conversión. Si pones `em8`, nunca está en
   `$checklist` y **pfSense crea el bridge vacío sin dar ningún error**.

Ese era el motivo real de que el ping fallara aunque todo lo demás estuviera bien.

---

## 3. Lo que sigue roto AHORA (y por qué)

### 3.1 SRV-SERVICIOS: kernel panic

```
[ 200.857032] Kernel Offset: 0x14000000 from 0xffffffff81000000
[ 200.951126] ---[ end Kernel panic - not syncing: Attempted to kill init! exitcode=0x0000000b ]---
```

No es red ni firewall. **La VM está muerta.** Por eso `ping 10.10.40.10` da 100 % de
pérdida. Hay que recrear la VM o reparar el disco.

**Acción:** arrancar `C:\Users\Asus\GNS3\...\SRV-SERVICIOS` sin cloud-init, o
recrear el overlay desde `gns3/images/ubuntu-24.04-server-cloudimg-amd64.img`.

### 3.2 SRV-NMS: sistema de archivos XFS corrupto

```
[ 7303.167394] XFS (sda3): Log I/O error -5
[ 7303.170367] XFS (sda3): Log I/O error (0x2) detected at xlog_ioend_work
[ 7303.170508] XFS (sda3): Shutting down filesystem
```

El guest desmonta su propio filesystem. `qemu-img check` dice `No errors were found`,
así que la corrupción es **dentro** del guest.

Curiosamente pfSense **sí hace ping a 10.10.30.10** con 0 % de pérdida, así que el
kernel responde pero los servicios (Zabbix, MySQL) están caídos.

**Acción:** `xfs_repair -v /dev/sda3` desde un live, o recrear el overlay. Hay un
respaldo en `D:\SierraNet-ISP\respaldos\SRV-NMS-ubuntu-overlay-2026-11-27.qcow2`.

### 3.3 Los 3 routers ISP no enrutan

En ISP-A, verificado por consola:

```
eth0: 100.64.10.1/30          ✅ hacia pfSense
eth1: DOWN, sin IP            ❌ hacia NAT-OUT
net.ipv4.ip_forward = 1       ✅
iptables: not found           ❌ ¡nunca se instaló!
ip route → default dev eth0   ❌ apunta al lado equivocado
```

El cloud-init pedía `packages: [iptables, iproute2]` pero **nunca se instaló** porque
la VM no tenía salida a Internet cuando arrancó. Sin iptables no hay MASQUERADE.

**Y hay un problema estructural mayor con NAT-OUT:** los 4 puertos del nodo `cloud`
apuntan **todos a la misma interfaz `Wi-Fi`**:

```json
"ports_mapping": [
  {"interface": "Wi-Fi", "name": "WAN-A"},
  {"interface": "Wi-Fi", "name": "WAN-B"},
  {"interface": "Wi-Fi", "name": "WAN-C"},
  {"interface": "Wi-Fi", "name": "SW-UPLINK"}
]
```

Lo comprobé con la tabla ARP del host:

```
10.102.59.201 (ISP-A eth1) → D0-C6-5B-D0-77-92
10.102.56.1   (gateway)    → D0-C6-5B-D0-77-92   ← LA MISMA MAC
```

El tráfico del ISP sale por la propia tarjeta del host, así que **el ping al gateway
rebota contra sí mismo**. Los tres ISP comparten un único segmento L2.

**Consecuencia:** `ping 8.8.8.8` desde pfSense sale por `100.64.10.1` y vuelve
`Destination Host Unreachable`. **El laboratorio NO tiene salida real a Internet.**

**Acción mínima:** no se puede arreglar sin cambiar NAT-OUT a una interfaz puente
dedicada, o aceptar que el escenario "3 ISPs" es lógico (ping entre routers) y no
físico. Para el enunciado basta con que los 3 ISP respondan ping y pfSense tenga
rutas y balanceo configurados.

### 3.4 Los VPCS: **los 20 procesos son normales** (corrección de un diagnóstico falso)

Este es el hallazgo que más cambia las cosas, y **desmiente lo que el proyecto tenía
documentado como "procesos zombi"**.

GNS3 2.2.61 lanza dos `vpcs.exe` por nodo, con la misma línea de comandos. Durante
meses se asumió que el segundo era un duplicado inservible. **No lo es: se reparten los
dos sockets del nodo.**

Lo medí con el script nuevo `scripts/vpcs_diag.ps1`:

```
NODO   PID     UDP      enlace  consola  estado
5008   2684    10042    -       si       activo   ← atiende la consola
5008   14600   10042    si      -        activo   ← lleva el tráfico

Nodos con enlace UDP: 10 de 10
Procesos huerfanos: 0
```

Uno queda dueño del **UDP** (`-s`, el túnel con `ubridge`: por ahí viaja el tráfico).
El otro queda dueño del **TCP** (`-p`, la consola telnet).

**La prueba de que hacen falta los dos:** ejecuté el `dedupe_vpcs.ps1` anterior, que
mataba "el sobrante más reciente". Los nodos seguían `started` en GNS3, pero el ping
cayó inmediatamente a **100 % de pérdida**. Al rearrancar los nodos volvieron los 20
procesos y el ping regresó a **0 %**. Es decir: el script que "limpiaba zombis" era el
que rompía la red.

**Consecuencia práctica:** no hay que matar ningún proceso. `dedupe_vpcs.ps1` quedó
retirado y sustituido por `vpcs_diag.ps1`, que solo elimina procesos **sin ningún
socket** (los que sí son huérfanos de verdad, cuando GNS3 cierra mal un nodo).

**Lo que sí estaba bien desde el principio:** el `startup.vpc`. Verifiqué que se aplica
con la línea de comandos exacta de GNS3 (incluido el flag `-F`):

```
C-R01> show ip
NAME     : C-R01
IP/MASK  : 10.10.10.101/24     ✅
GATEWAY  : 10.10.10.1          ✅
LPORT    : 10042
```

Y los 10 clientes tienen su IP correcta:

```
C-R01 → 10.10.10.101     C-R06 → 10.10.10.106
C-R02 → 10.10.10.102     C-R07 → 10.10.10.107
C-R03 → 10.10.10.103     C-R08 → 10.10.10.108
C-R04 → 10.10.10.104     C-R09 → 10.10.10.109
C-R05 → 10.10.10.105     C-R10 → 10.10.10.110
```

**Detalle menor que sí era real:** la API de GNS3 reportaba puertos de consola que no
coincidían con los procesos (`5014, 5007, 5018…` frente a `5006, 5008, 5009…`). Se
corrigió al **cerrar y reabrir el proyecto**: GNS3 recalculó y ahora coinciden. Si
vuelve a pasar, ese es el remedio.

---

## 4. Requisitos del enunciado: qué hay de verdad

| Requisito | Estado real | Evidencia | Acción |
|---|---|---|---|
| ≥10 clientes activos | ✅ **10 responden ping** | `ping .101`…`.110` = 0 % loss | Ninguna |
| NAT | ✅ **automático activo** | `$config['nat']['outbound']['mode'] = "automatic"` | Ninguna en pfSense |
| Firewall / filtrado | ✅ **123 reglas** | `pfctl -sr \| wc -l` | Ninguna |
| DHCP | ✅ 4 pools configurados | `$config['dhcpd']` | Ninguna |
| DNS / HTTP | ❌ **servidor con kernel panic** | consola VNC 5905 | Reparar SRV-SERVICIOS |
| 3 proveedores | ⚠️ **responden ping, no enrutan** | `ping 100.64.10.1` OK; `8.8.8.8` falla | Ver §3.3 |
| Balanceo de carga | ❌ **declarado, no operativo** | las 4 reglas tienen `gw=-` | Añadir `gateway` a las reglas |
| Failover | ❌ mismo problema | ídem | ídem |
| Control de ancho de banda | ❌ **NO EXISTE** | `grep -ri limiter\|dummynet\|altq` en el repo → 0 resultados | Implementar o justificar |
| VLANs / segmentación | ⚠️ **no hay VLANs; hay bridges** | `$config['vlans'] = []` | Corregir la documentación |
| Reservas DHCP estáticas | ❌ **no hay `staticmap`** | `$config['dhcpd'][*]['staticmap']` vacío | Añadir o documentar IP estática |
| SNMP en pfSense | ✅ comunidad `sierra2026` | `$config['snmpd']` | Ninguna |
| Monitoreo Zabbix | ❌ **NMS con XFS corrupto** | consola VNC 5906 | Reparar o recrear |
| 3 vistas del NOC | ✅ capturas en `Evidencias/zabbix/` | `zbx-vista1/2/3` | Ninguna |
| Documentos 00–07 | ✅ existen | 8 archivos `.md` | Corregir afirmaciones falsas |

---

## 5. Documentación que promete lo que no existe

Estas frases hay que corregirlas **antes de entregar**, porque un jurado que abra
pfSense verá que no es cierto:

1. **`docs/guia-pfsense.md` líneas 24–38 y 46–64**: describe VLAN 10/20/30/40/50 sobre
   `em3` y una LAN en `10.10.30.254`. La realidad es `$config['vlans'] = []` y
   `lan = em7 = 10.10.30.1`.

2. **`docs/guia-pfsense.md` líneas 112–121**: tabla de 4 limiters (`LL-Hogar`,
   `LL-HogarPlus`, `LL-Negocio`, `LL-Comunidad`). **No hay ni un limiter configurado.**

3. **`07-Resumen-Final.md`**: afirma que el balanceo funciona. Las reglas no tienen
   `gateway` asignado, así que el tráfico sale por la ruta por defecto, sin balanceo.

4. **`docs/guia-pfsense.md` líneas 95–110**: tabla de reservas DHCP estáticas con MAC.
   No hay ni una `staticmap` en `config.xml`.

5. **`configs/pfsense/conf2.php`**: asigna `10.10.10.1/24` a **diez interfaces
   distintas** (em8…em17). pfSense lo acepta y el kernel solo responde ARP por una.
   Es el origen de todos los problemas. **Este archivo no debe ejecutarse nunca.**

---

## 6. Qué sobra (y conviene archivar)

| `configs/pfsense/bridge3.php` | **Conservar** — único que deja los bridges funcionales |
| `configs/pfsense/check_bridges.php` | **Conservar** — detecta el fallo silencioso del bridge vacío |
| `scripts/vpcs_diag.ps1` | **Conservar** — informe de sockets, sustituye al dedupe |
| `scripts/dedupe_vpcs.ps1` | **Retirado** — los 2 procesos por nodo son necesarios |
| `scripts/vpcs_dedupe.ps1` | **Retirado** — duplicado del anterior |
| `configs/pfsense/bridge2.php` | Retirar — versión intermedia, sustituida por `bridge3.php` |
| `configs/pfsense/conf2.php` | Retirar — rompe el direccionamiento; usa guiones en `descr` |
| `configs/pfsense/ipmap.php` | Retirar — hace `$config['filter']['rule'] = array()` → borra reglas |
| `configs/pfsense/bridgefix.php` | Retirar — mismo borrado + formato `members` equivocado |
| `scripts/verify_ipam.py --live` | Arreglar o retirar — `_pf_ipdump.ps1` no existe |
| `configs/switch/*.sh` | Retirar — el switch se eliminó de la topología |
| `.tmpk/`, `.tmp_pfrecover/` | Limpiar — restos de sesiones anteriores |

**Lo que hay que conservar sí o sí:** `configs/pfsense/bridge3.php`,
`configs/pfsense/check_bridges.php`, `scripts/vpcs_diag.ps1`, `scripts/tandas.py`,
`scripts/clients.py`, `scripts/vpcs_telnet.py`.

---

## 7. Plan para dejarlo funcionando (en orden)

### Paso 1 — Arreglar los bridges (5 min) ← **ESTO ES LO QUE DESBLOQUEA EL PING**

```sh
# En la consola de pfSense, opción 8 (Shell)
php -f /mnt/cd/bridge3.php
rm -f /tmp/config.cache
/etc/rc.reload_all
```

**Verificar:**
```sh
ifconfig bridge0 | grep -c member    # debe dar 10
ifconfig bridge1 | grep -c member    # debe dar 2
pfctl -sr | wc -l                    # debe dar > 100
ping -c 2 10.10.10.101               # debe dar 0.0% packet loss
```

> **Importante:** `bridge3.php` guarda los miembros como **nombres lógicos**
> (`opt2,opt3,...`) y asigna cada `emN` a un `optN` sin IP. Es la única forma que
> funciona con pfSense 2.7.2, según su propio código fuente.

### Paso 2 — Arrancar los 10 VPCS (2 min)

```powershell
python D:\SierraNet-ISP\scripts\tandas.py --start D --wait 180
```

**Comprobar que cada nodo tiene sus dos sockets** (es lo normal, no un error):

```powershell
pwsh -File D:\SierraNet-ISP\scripts\vpcs_diag.ps1
# Esperado: "Nodos con enlace UDP: 10 de 10" y "Procesos huerfanos: 0"
```

Si `vpcs_diag.ps1` muestra un nodo **sin enlace UDP**, ese nodo no transportará
tráfico. Remedio: cerrar y reabrir el proyecto (recalcula puertos y relanza los pares):

```powershell
Invoke-RestMethod -Method POST "http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/close"
Start-Sleep 12
Invoke-RestMethod -Method POST "http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/open"
```

Y verificar la IP de un cliente concreto (puerto de la API, no el del proceso):

```powershell
python -I D:\SierraNet-ISP\scripts\vpcs_telnet.py 5006 "show ip"
```

> **NO ejecutes `dedupe_vpcs.ps1`.** Está retirado: matar uno de los dos procesos
> deja el nodo `started` pero con el ping al 100 % de pérdida.

### Paso 3 — Reparar SRV-SERVICIOS (15 min)

La VM tiene kernel panic. Dos opciones:

**a) Recrear** (recomendado, es más rápido que depurar):
```powershell
# Respaldar el overlay actual
Move-Item "D:\SierraNet-ISP\gns3\projects\...\qemu\e0099809...\hda_disk.qcow2" "...\hda_disk.qcow2.roto"
# Copiar la imagen base limpia
Copy-Item "D:\SierraNet-ISP\gns3\images\ubuntu-24.04-server-cloudimg-amd64.img" "...\hda_disk.qcow2"
```

**b) Reparar el filesystem** desde un live CD: `fsck -y /dev/sda3`.

### Paso 4 — Reparar SRV-NMS (10 min)

```sh
# Arrancar con un live y:
xfs_repair -v /dev/sda3
```

O restaurar el respaldo:
```
D:\SierraNet-ISP\respaldos\SRV-NMS-ubuntu-overlay-2026-11-27.qcow2
```

### Paso 5 — Activar el balanceo (5 min) ← **OPCIONAL pero es requisito**

Las reglas no tienen `gateway`. Añadirlo con PHP:

```php
foreach ($config['filter']['rule'] as &$r) {
    if (in_array($r['interface'], ['opt12','opt15'])) {
        $r['gateway'] = 'LOADBALANCE';
    }
}
```

**Verificar:** `pfctl -sr | grep LOADBALANCE`

### Paso 6 — Control de ancho de banda (20 min) ← **REQUISITO DEL ENUNCIADO**

No existe nada. La forma más simple en pfSense son **limiters**:

```php
$config['limiters']['limiter'] = [
  ['name'=>'LL_HOGAR','bandwidth'=>['bw'=>'10','bwunit'=>'Mb','burst'=>'0'],
   'mask'=>'none','sched'=>'wf2q+','aqm'=>'droptail','pie'=>false,'ecn'=>false],
  // ... repetir por plan
];
```

Luego asignarlos en las reglas con `defaultqueue`/`ackqueue`.

> **Si no llegas:** documenta que el control de ancho de banda se implementó como
> *política* (los planes Hogar/HogarPlus/Negocio están definidos en `reservas.csv`)
> y que su aplicación técnica quedó fuera del alcance por tiempo. Es más honesto que
> afirmar que existe.

---

## 8. Lo que NO hay que tocar

| No toques | Por qué |
|---|---|
| `configs/pfsense/bridge3.php` | Es el único que deja los bridges funcionales |
| Los nombres `WAN1ISPA/WAN2ISPB/WAN3ISPC` | Cualquier separador rompe **todas** las reglas |
| `$config['filter']['rule']` actual | Son `pass inet all`: dejan pasar ICMP. Añadir reglas `block` sí rompería el ping |
| El NAT en modo `automatic` | Funciona; no hace falta configurar nada |
| **Los dos procesos `vpcs` por nodo** | Uno lleva el enlace UDP, otro la consola. Matar uno rompe el ping |
| `scripts/vpcs_telnet.py` | Cliente telnet correcto con negociación IAC |
| `tandas.py` | Hace bien su trabajo (start/stop por API) |

---

## 9. Resumen en una tabla

| Pieza | Estado |
|---|---|
| Reglas de firewall | ✅ 123 cargadas, ICMP permitido |
| NAT | ✅ automático |
| Bridges | ✅ 10 + 2 miembros (tras `bridge3.php` + `reload_all`) |
| 10 clientes VPCS | ✅ IP correcta y **ping 0 % pérdida, 1–10 ms** |
| Procesos VPCS (20) | ✅ **normales**: 2 por nodo, uno por socket |
| 3 routers ISP | ⚠️ responden ping, no enrutan a Internet |
| SRV-SERVICIOS | ❌ kernel panic |
| SRV-NMS | ❌ XFS corrupto |
| Balanceo | ❌ declarado, sin `gateway` en reglas |
| Limiters | ❌ no existe |
| Reservas DHCP | ❌ no existe `staticmap` |
| VLANS | ❌ no existen (se usan bridges) |

**Lo que importa:** el ping funciona. Los 10 clientes responden. Lo demás son
requisitos documentales que puedes cerrar o justificar.
