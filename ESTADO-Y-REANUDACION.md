# Estado técnico y procedimiento de arranque — SierraNet

> **Fecha:** 28 de noviembre de 2026, 20:40
> **Propósito:** que cualquiera (tú dentro de 3 días, o el jurado) sepa en 2 minutos
> en qué estado está el laboratorio y cómo levantarlo sin repetir los errores.

---

## 1. Estado actual, medido

| Comprobación | Resultado | Cómo se verificó |
|---|---|---|
| Proyecto GNS3 | `closed` | `curl /v2/projects` |
| Procesos `vpcs` | **0** (había 20 huérfanos, 205 MB) | `Get-Process vpcs` |
| Procesos `ubridge` | **0** (había 17) | `Get-Process ubridge` |
| Procesos `qemu` | **0** | `Get-Process qemu-system-x86_64` |
| RAM del host libre | 0,94 GB (juego abierto) | `Win32_OperatingSystem` |
| `ping 10.10.10.101` | 100 % pérdida (todo parado) | — |

**Conclusión:** el laboratorio está **detenido y limpio**. No hay procesos
huérfanos. Es el mejor punto de partida posible para la reconstrucción v2.

## 2. Requisito de RAM antes de arrancar

| Concepto | RAM |
|---|---|
| Suma configurada de las VMs | 4 428 MB |
| Overhead de QEMU + ubridge + gns3server | ~700 MB |
| **Necesario** | **≈ 5,1 GB libres** |

Con un juego abierto no entra. **Cierra el juego y el navegador antes de arrancar
el laboratorio** y vuelve a abrirlos cuando esté arriba (GNS3 no necesita que
estés mirándolo, pero sí la RAM).

Comando para comprobar antes de arrancar:

```powershell
powershell -NoProfile -Command "\$os=Get-CimInstance Win32_OperatingSystem; 'Libre: {0:N2} GB' -f (\$os.FreePhysicalMemory/1MB)"
```

Si da menos de 5 GB, no arranques la tanda C todavía.

## 3. Orden de arranque (no invertible)

```powershell
cd D:\SierraNet-ISP

# 1. Red troncal: pfSense + 3 ISPs + NAT-OUT
python scripts\tandas.py --start A --wait 240

# 2. Switch
python scripts\tandas.py --start B --wait 30

# 3. Servidores (necesita RAM)
python scripts\tandas.py --start C --wait 420

# 4. Clientes
python scripts\tandas.py --start D --wait 180      # 10 residenciales
python scripts\tandas.py --start E --wait 60       # 2 de negocio
```

**Por qué este orden:** `A` es el único que no depende de nada. `B` necesita que
`A` esté arriba para que el tronco tenga gateway. `C` consume la RAM reservada
para servidores y debe arrancar con `A` y `B` ya estables. `D` y `E` solo
necesitan el switch.

## 4. Verificación tras arrancar

```powershell
# Los 12 clientes deben responder
1..10 | ForEach-Object { ping -n 1 -w 1000 "10.10.10.$($_+100)" }
ping -n 2 10.10.20.101
ping -n 2 10.10.20.102

# El switch debe tener las VLANs
# (desde la consola de SW-CORE)
show vlan
```

Desde la consola de pfSense (opción 8, Shell):

```sh
ifconfig | grep -E "^vlan|inet 10.10"
pfctl -sr | wc -l              # debe ser > 100
dnctl pipe show                # los 4 limiters
```

## 5. Qué se rompe tras un apagón (y cómo se arregla)

Basado en incidentes reales de este proyecto:

| Síntoma | Causa | Remedio |
|---|---|---|
| `ping` 100 % pérdida pero las IPs son correctas | Nombres de interfaz con guion → `pfctl` carga 0 reglas | Renombrar sin separadores, `rm /tmp/config.cache && /etc/rc.reload_all` |
| 2 procesos `vpcs` por nodo | **Normal**: uno lleva UDP, otro la consola | **No matarlos.** Matar uno rompe el ping |
| Puertos de consola que no coinciden con la API | Desincronización de GNS3 | Cerrar y reabrir el proyecto |
| Zabbix inaccesible desde el host | El reenvío de puerto se pierde al reiniciar la VM | `python scripts\nms_nic.py` |
| MySQL con socket huérfano en SRV-SERVICIOS | Apagón abrupto | `rm /var/run/mysqld/mysqld.sock` y reiniciar |

## 6. Lo que NO hay que hacer nunca

| No hagas esto | Por qué |
|---|---|
| `Stop-Process -Name vpcs` | Mata también los procesos buenos del siguiente arranque |
| Ejecutar `dedupe_vpcs.ps1` / `vpcs_dedupe.ps1` | Retirados: matan el proceso que sostiene el socket UDP |
| Ejecutar `ipmap.php` o `bridgefix.php` | Hacen `$config['filter']['rule'] = array()` y borran todas las reglas |
| Ejecutar `conf2.php` | Asigna la misma IP a 10 interfaces |
| Poner guion, guion bajo o punto en el `descr` de una interfaz de pfSense | Rompe la carga de todas las reglas |
| Arrancar la tanda C con menos de 5 GB libres | Falla el arranque y deja huérfanos |

## 7. Acceso a los servicios

| Servicio | URL / comando |
|---|---|
| GNS3 (interfaz) | Aplicación de escritorio, o `http://127.0.0.1:3080` |
| Zabbix | `http://127.0.0.1:28080` (tras `nms_nic.py`; usuario `Admin`) |
| NOC | `python configs\servidores\noc.py` → `http://127.0.0.1:8081` |
| Grafana | `http://127.0.0.1:3000` |
| Consola de pfSense | VNC `127.0.0.1:5900` |
| Consola de un cliente VPCS | `python scripts\vpcs_telnet.py <puerto> "show ip"` |

## 8. Credenciales

| Sistema | Usuario | Contraseña |
|---|---|---|
| pfSense | `admin` | `sierra2026` |
| pfSense (shell) | `root` | `sierra2026` |
| SRV-SERVICIOS | `sierra` / `root` | `sierra2026` |
| Zabbix | `Admin` | `zabbix` |
| SNMP v2c | comunidad | `sierra2026` |
| Grafana | `admin` | `sierra2026` |

> Estas credenciales son de un laboratorio académico aislado. **No reutilizar en
> ningún sistema real.**
