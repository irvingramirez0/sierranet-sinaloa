# Segmentación y QoS — diseño de VLAN y limitadores

> **Fecha:** 28 de noviembre de 2026
> **Estado:** diseño aprobado, pendiente de implementar sobre el laboratorio
> **Requiere:** SW-CORE (`ethernet_switch`) + tronco 802.1Q hacia pfSense `em8`

---

## 1. Por qué VLANs sobre un switch y no bridges

La arquitectura anterior unía `em8…em17` en un `bridge0` dentro de pfSense. Eso
convierte el router en switch, y tiene cuatro consecuencias medidas:

| Consecuencia | Evidencia |
|---|---|
| pfSense necesita 24 adaptadores | `adapters: 24` en el `.gns3` |
| El bridge se crea **vacío sin dar error** | `interface_bridge_configure()` hace `continue` si el miembro no está en `get_configured_interface_list()` |
| Cualquier reconfiguración lo rompe | 9 ISOs semilla y 15 scripts PHP para repararlo |
| No hay separación real: un solo dominio de broadcast | Los 12 clientes en el mismo segmento |

**Con un switch nativo de GNS3:** pfSense baja a 8 adaptadores, el switch hace su
trabajo, y la separación es por VLAN etiquetada, verificable con `show vlan` en el
switch y con `ifconfig` en pfSense.

## 2. Mapa de puertos del SW-CORE

| Puerto | Modo | VLAN | Conecta a |
|---|---|---|---|
| `p0` | **trunk** | 10, 20, 40 nativas + etiquetadas | PFSENSE `em8` |
| `p1`–`p10` | access | 10 | C-R01 … C-R10 |
| `p11`–`p12` | access | 20 | C-N01, C-N02 |
| `p13` | access | 40 | SRV-SERVICIOS |
| `p14`–`p23` | access | 10 | **reserva / expansión** (sin conectar) |

> **Nota sobre SRV-NMS:** no va al switch. Cuelga de `em7` de pfSense, fuera de
> todo tronco. Es deliberado: así el monitoreo sobrevive a la caída del switch y
> puede reportarla (caso FCAPS *falla de un dispositivo*).

## 3. VLANs en pfSense

| Interfaz lógica | VLAN | Parent | IP | `descr` exacto |
|---|---|---|---|---|
| `vlan0` | 10 | `em8` | 10.10.10.1/24 | `VLAN10RES` |
| `vlan1` | 20 | `em8` | 10.10.20.1/24 | `VLAN20NEG` |
| `vlan2` | 40 | `em8` | 10.10.40.1/24 | `VLAN40SRV` |
| `lan` | — | `em7` | 10.10.30.1/24 | `GESTION` |
| `wan` | — | `em2` | 100.64.10.2/30 | `WAN1ISPA` |
| `wan2` | — | `em3` | 100.64.20.2/30 | `WAN2ISPB` |
| `wan3` | — | `em4` | 100.64.30.2/30 | `WAN3ISPC` |

**Regla de nomenclatura:** ninguno de esos `descr` lleva `-`, `_`, `.` ni espacio.
Un guion hace que `pfctl` lea `$WAN1-ISP-A` como `$WAN1` seguido de `-ISP-A`,
falle la macro y **aborte la carga de las 123 reglas**. `pfctl -sr | wc -l` daría 0.

## 4. Reglas de firewall por zona

Orden de evaluación (pfSense evalúa de arriba abajo, primera coincidencia gana):

| # | Zona | Acción | Destino | Propósito |
|---|---|---|---|---|
| 1 | `VLAN10RES` | **block** | `10.10.30.0/24` puerto 22 | Impide que un cliente administre el plano de gestión |
| 2 | `VLAN20NEG` | **block** | `10.10.30.0/24` puerto 22 | Ídem para negocios |
| 3-14 | `VLAN10RES`, `VLAN20NEG` | pass | any + limiter | Cada cliente con su tasa |
| 15 | `VLAN10RES` | pass | any | Comodín residencial |
| 16 | `VLAN20NEG` | pass | any | Comodín negocios |
| 17 | `VLAN40SRV` | pass | any | Servidores accesibles |
| 18 | `GESTION` | pass | any | Administración total (plano de gestión) |

**El orden importa: primera coincidencia gana.** Los dos bloqueos van
*primero*. Si un `pass any` de zona fuera antes —como estaba escrito aquí en
una versión anterior— el bloqueo nunca se aplicaría.

Las reglas 1 y 2 son el **incidente de seguridad demostrable** del requisito FCAPS S:
un cliente intenta `ssh admin@10.10.30.1` y recibe *timeout*, mientras el NMS sí
puede.

## 5. Limitadores (dummynet)

### 5.1 Definición de pipes

| Nombre | Tasa | Burst | Cola | Plan |
|---|---|---|---|---|
| `LL_HOGAR` | 10 Mbps | 0 | 50 | Hogar (6 clientes) |
| `LL_HOGARPLUS` | 20 Mbps | 0 | 50 | HogarPlus (2 clientes) |
| `LL_COMUNIDAD` | 5 Mbps | 0 | 25 | Comunidad (2 clientes) |
| `LL_NEGOCIO` | 30 Mbps | 0 | 50 | Negocio (2 clientes) |

### 5.2 Aplicación

Una **regla flotante por cliente**, no una por segmento. Es lo que permite capar a
un cliente concreto en vivo, que es el caso FCAPS *"cliente con consumo elevado"*.

| Cliente | IP | Limiter |
|---|---|---|
| C-R01 | 10.10.10.101 | `LL_HOGAR` |
| C-R02 | 10.10.10.102 | `LL_HOGAR` |
| C-R03 | 10.10.10.103 | `LL_HOGAR` |
| C-R04 | 10.10.10.104 | `LL_HOGAR` |
| C-R05 | 10.10.10.105 | `LL_HOGAR` |
| C-R06 | 10.10.10.106 | `LL_HOGAR` |
| C-R07 | 10.10.10.107 | `LL_HOGARPLUS` |
| C-R08 | 10.10.10.108 | `LL_HOGARPLUS` |
| C-R09 | 10.10.10.109 | `LL_COMUNIDAD` |
| C-R10 | 10.10.10.110 | `LL_COMUNIDAD` |
| C-N01 | 10.10.20.101 | `LL_NEGOCIO` |
| C-N02 | 10.10.20.102 | `LL_NEGOCIO` |

### 5.3 Cómo se verifica (sin mentir)

VPCS **no tiene iperf3** ni capacidad de medir throughput real. Por tanto la
verificación se hace con los contadores del propio dummynet:

```sh
# En la shell de pfSense
dnctl pipe show
# Salida esperada: 4 pipes con BW limit, y contadores que crecen

dnctl queue show
# Muestra paquetes en cola y DROPS cuando el cliente supera su tasa

pfctl -vvsr | grep -A2 LL_HOGAR
# Muestra "Evaluations" y "packets" por regla
```

Procedimiento de demostración:

1. `dnctl pipe show` → anotar contadores en reposo.
2. Desde C-R09 (5 Mbps, el más bajo) inundar con `ping -l 1400 -t 10.10.30.1`.
3. `dnctl pipe show` → los contadores de `LL_COMUNIDAD` crecen muy por debajo de
   los de un cliente con plan superior.
4. Opcional si `iperf3` sigue en SRV-SERVICIOS: medida real entre segmentos.

**Lo que NO se va a afirmar:** que existe una gráfica de Mbps por cliente. No
existe, y la documentación no lo dirá.

## 6. Verificación de aceptación

| # | Prueba | Comando | Éxito |
|---|---|---|---|
| 1 | VLANs en pfSense | `ifconfig \| grep vlan` | 3 VLANs con IP |
| 2 | Tronco en el switch | `show vlan` (consola SW-CORE) | VLAN 10/20/40 con puertos |
| 3 | Aislamiento | `ping 10.10.20.101` desde C-R01 | Responde por el router, no por L2 |
| 4 | Reglas cargadas | `pfctl -sr \| wc -l` | > 100 |
| 5 | Static maps | `grep -c staticmap /cf/conf/config.xml` | 12 |
| 6 | Limiters | `dnctl pipe show` | 4 pipes |
| 7 | SSH bloqueado desde LAN | `ssh 10.10.30.1` desde C-R01 | timeout |
| 8 | SSH permitido desde gestión | `ssh 10.10.30.1` desde SRV-NMS | login |
