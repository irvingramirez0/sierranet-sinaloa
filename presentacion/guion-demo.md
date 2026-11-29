# Guion de demostración — SierraNet Sinaloa

> **Duración objetivo:** 7 minutos
> **Requisito previo:** laboratorio arrancado y verificado (ver §0)
> **Regla de oro:** si algo falla en vivo, no se improvisa una explicación: se
> muestra la evidencia ya capturada y se dice qué falló. Un jurado prefiere un
> fallo explicado a una afirmación que no se sostiene.

---

## §0. Antes de entrar (10 minutos antes)

### 0.1 Liberar RAM

El laboratorio necesita **≈ 5,1 GB libres**. Cerrar:

- El juego (consume todo lo disponible)
- Brave / Chrome
- Discord

```powershell
powershell -NoProfile -Command "\$os=Get-CimInstance Win32_OperatingSystem; 'Libre: {0:N2} GB' -f (\$os.FreePhysicalMemory/1MB)"
```

Si da menos de 5 GB, **no arrancar la tanda C**.

### 0.2 Arrancar por tandas

```powershell
cd D:\SierraNet-ISP
python scripts\tandas.py --start A --wait 240     # pfSense + 3 ISP
python scripts\tandas.py --start B --wait 30      # SW-CORE
python scripts\tandas.py --start C --wait 420     # servidores
python scripts\tandas.py --start D --wait 180     # 10 VPCS
python scripts\tandas.py --start E --wait 60      # 2 VPCS negocio
```

### 0.3 Verificación previa (no saltar)

```powershell
# Los 12 clientes responden
1..10 | ForEach-Object { ping -n 1 -w 1000 "10.10.10.$($_+100)" }
ping -n 1 10.10.20.101
ping -n 1 10.10.20.102
```

Y en la consola de pfSense (opción 8):

```sh
pfctl -sr | wc -l        # > 100
dnctl pipe show          # 4 pipes
ifconfig | grep vlan     # 3 VLANs
```

Si alguna de las cuatro falla, **no empezar la demo**: primero reparar.

---

## §1. La topología (60 s)

**Qué mostrar:** la ventana de GNS3 con la topología completa y los 21 nodos en
verde.

**Qué decir:**

> «Esta es la red de SierraNet: tres proveedores, un router perimetral pfSense, un
> switch de distribución con tres VLAN, doce clientes y dos servidores. El servidor
> de monitoreo no cuelga del switch a propósito: está en un puerto dedicado para
> que, si el switch cae, el monitoreo siga vivo y pueda reportarlo.»

**Evidencia de respaldo:** `Evidencias/diagramas/`.

---

## §2. Conectividad y segmentación (90 s)

**Qué mostrar,** en la consola de pfSense:

```sh
# 1. Los 12 clientes responden
ping -c 2 10.10.10.101
ping -c 2 10.10.20.101

# 2. Las VLAN existen de verdad
ifconfig | grep -E "^vlan|inet 10.10"

# 3. Las reglas están cargadas
pfctl -sr | wc -l
```

**Qué decir:**

> «Tres VLAN 802.1Q reales sobre un tronco hacia el switch: la 10 residencial, la 20
> de negocios y la 40 de servicios. La gestión va aparte, en un puerto dedicado.
> Las reglas de firewall están cargadas: más de cien.»

**Trampa frecuente:** si `pfctl -sr | wc -l` da **0**, es el fallo de nombres con
guion. Decirlo así: «esto es exactamente el fallo que documentamos como incidencia
R1; el remedio es quitar el guion del nombre de la interfaz».

---

## §3. Servicios de red (60 s)

**Qué mostrar,** desde el NMS o desde pfSense:

```sh
# DNS
dig @10.10.40.10 sierranet.lan

# HTTP
curl -I http://10.10.40.10
```

**Qué decir:**

> «DHCP con doce reservas estáticas, DNS con la zona `sierranet.lan`, HTTP en el
> servidor de servicios y SSH para administración. Cada servicio tiene su prueba.»

**Si el servidor no arrancó:** mostrar `Evidencias/reportes/caso-04.txt` y decir
que la VM se recreó tras el kernel panic, con el procedimiento en
`ESTADO-Y-REANUDACION.md` §5.

---

## §4. Control de ancho de banda (90 s)

**Qué mostrar,** en la consola de pfSense:

```sh
# 1. Los 4 limitadores existen
dnctl pipe show

# 2. Estado en reposo
dnctl queue show
```

Y desde la consola de `C-R09` (plan Comunidad, 5 Mbps):

```
ping 10.10.30.1 -l 1400 -t
```

Volver a pfSense:

```sh
dnctl queue show      # cola y DROPS creciendo
dnctl pipe show       # contadores del LL_COMUNIDAD
```

**Qué decir:**

> «Cada cliente tiene su limitador según el plan contratado. Este cliente es del
> plan Comunidad, cinco megabits. Al saturarlo, el pipe empieza a encolar y a
> descartar: eso es el control funcionando. No hay gráfica de megabits por cliente
> porque los clientes simulados no tienen agente de medición; la evidencia es la
> cola y las gotas del propio dummynet.»

**No decir:** «tenemos métricas de consumo por cliente en Grafana». No es cierto.

---

## §5. Monitoreo (90 s)

**Qué mostrar,** en este orden:

1. **Zabbix** (`http://127.0.0.1:28080`): hosts, última data, un trigger en PROBLEM.
2. **Grafana** (`http://127.0.0.1:3000`): dashboard de disponibilidad.
3. **NOC** (`http://127.0.0.1:8081`): las tres vistas.

**Qué decir:**

> «Zabbix recolecta por SNMP del router y por ICMP de los doce clientes. Tiene las
> tres vistas que pide el proyecto: estado general, mapa de topología y alertas con
> métricas. Grafana lee de Zabbix para las gráficas históricas.»

**Si Grafana no conecta:** mostrar el NOC Python y decir que cubre las tres vistas;
Grafana es valor añadido.

---

## §6. Falla y recuperación (90 s) — el caso FCAPS completo

**Qué mostrar,** en GNS3:

1. Parar el nodo `ISP-A`.
2. En Zabbix: el trigger de disponibilidad pasa a PROBLEM en segundos.
3. En pfSense: `ping -c 2 10.10.10.101` → **sigue respondiendo**.
4. Arrancar `ISP-A` de nuevo.

**Qué decir:**

> «Apago un proveedor. El monitor lo detecta, pfSense conmuta el gateway al
> siguiente del grupo y los clientes no pierden conectividad. Esto cubre las cinco
> funciones FCAPS a la vez: falla (F), configuración del gateway (C), contabilidad
> del tráfico que se desvía (A), desempeño medido en tiempo de conmutación (P) y
> registro del evento (S).»

**Tiempo a medir:** anotar el tiempo entre apagar el ISP y la alerta.

---

## §7. Cierre (30 s)

**Qué decir:**

> «Y esto es lo que deliberadamente **no** hace: el laboratorio no tiene salida real
> a Internet, porque los tres proveedores comparten una sola tarjeta de red del
> host. Lo documentamos como limitación en lugar de afirmar un balanceo que no
> podemos medir. Lo que sí está: segmentación real, servicios, control de ancho de
> banda, monitoreo y once casos FCAPS.»

---

## Plan B por si algo no arranca

| Falla | Qué hacer |
|---|---|
| pfSense no arranca | Mostrar `Evidencias/capturas/pfsense/` y el `config.xml` respaldado |
| Servidores no arrancan por RAM | Cerrar todo, arrancar solo tanda A + B, y explicar los servidores con capturas |
| Zabbix no responde | El NOC Python cubre las tres vistas; mostrarlo |
| Los VPCS no responden | Cerrar y reabrir el proyecto; si persiste, mostrar los reportes de caso |
| Grafana no conecta | Decir que corre en el host y depende del reenvío de puerto del NMS |

**Lo que nunca se hace:** inventar una explicación técnica en vivo.
