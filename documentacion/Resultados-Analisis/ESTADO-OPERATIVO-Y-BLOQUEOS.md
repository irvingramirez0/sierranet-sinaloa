# Estado operativo del laboratorio ahora mismo (2026-11-28 13:51)

Comprobado contra la API de GNS3, los procesos del host y la memoria del proyecto.

## Estado de los 20 nodos

| Nodo | Tipo | GNS3 | Realidad |
|---|---|---|---|
| PFSENSE | qemu 1024 MB | `started` | arrancado |
| ISP-A / ISP-B / ISP-C | qemu 192 MB | `started` | arrancados |
| NAT-OUT / MGMT-HOST | cloud | `started` | sin CPU |
| C-R01…C-R10 | vpcs | `started` | **20 procesos para 10 nodos** |
| SRV-NMS | qemu | **`stopped`** | sin Zabbix |
| SRV-SERVICIOS | qemu | **`stopped`** | sin DNS/HTTP |
| C-N01 / C-N02 | qemu | `stopped` | normales en esta fase |

RAM: **15.63 GB totales, 2.27 GB libres**. Laboratorio = 2.15 GB. Discord + Brave ≈ 1.9 GB.

---

## Bloqueante 1 — Los 20 procesos `vpcs` zombis

```
5006×2  5008×2  5009×2  5011×2  5013×2
5016×2  5017×2  5020×2  5021×2  5022×2
        todos de 13:17–13:18
```

GNS3 2.2.61 marca C-R01…C-R10 como `started`, pero ninguno de esos procesos atiende la consola que GNS3 reporta (5007…5030). Cada puerto tiene **dos dueños del mismo socket UDP** (`-s 10102…10121`).

Es la avería #4 de `memory/sierranet-apagon-recuperacion.md`. El remedio está escrito allí: **cerrar y reabrir el proyecto** prueba a GNS3 a limpiar los duplicados, pero **detiene también los QEMU**, así que después hay que rearmar las tandas.

**Orden correcto (no invertible):**

```powershell
# 1. parar todo por API para que no queden huérfanos
python D:/SierraNet-ISP/scripts/tandas.py --stop-all
# 2. cerrar y reabrir el proyecto  -> libera los 20 zombis
Invoke-RestMethod -Method POST "http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/close"
Start-Sleep 15
Invoke-RestMethod -Method POST "http://127.0.0.1:3080/v2/projects/92661fd2-83c8-470e-beaf-480a60bf631b/open"
# 3. comprobar que NO quedan vpcs duplicados
(Get-Process vpcs -ErrorAction SilentlyContinue).Count      # debe ser 0
# 4. rearmar A -> C -> D (necesita ~4 GB libres antes del paso C)
python D:/SierraNet-ISP/scripts/tandas.py --start A --wait 240
python D:/SierraNet-ISP/scripts/tandas.py --start C --wait 420
python D:/SierraNet-ISP/scripts/tandas.py --start D --wait 180
```

Si tras el paso 3 el contador no es 0, quedan huérfanos y hay que matarlos por PID (no por nombre: `Stop-Process -Name vpcs` mata también los buenos del siguiente arranque).

## Bloqueante 2 — La RAM

`--start C` pide 3 GB (SRV-SERVICIOS) + 2 GB (SRV-NMS). Con 2.27 GB libres **falla**. Antes de armar la tanda C hay que liberar ~4 GB: cerrar Discord, Brave y cualquier VM externa a GNS3. Los overrides recomendados son 3 GB para el NMS (ver la síntesis de `diseno-zabbix-sierranet`) y volver a 2 GB después de la demo.

---

## Bloqueante 3 — El arranque no puede verificar las IPs (lo que pediste)

Tu requisito literal: *"en los scripts de arranque también verifica eso [que las IPs no colisionen ni estén reservadas]"*.

Hoy **no se cumple**:

| Pieza | Problema |
|---|---|
| `scripts/boot_noc.sh:100` | llama a `scripts/start_clients.py`, que **nunca existió** en git → el paso 6 falla en silencio |
| `scripts/tandas.py` | no valida direccionamiento; solo `POST start`/`stop` |
| `scripts/verify_ipam.py --live` | depende de `_pf_ipdump.ps1`, que no existe → siempre avisa y se omite |
| `verify_ipam.py` | `check_expected_clients(rep, devices, clientes, clientes)` compara los clientes contra sí mismos |
| `configs/ipam.json` | describe `bridge0`, que pfSense **no tiene** configurado |

### Lo que hay que construir para cumplir el requisito

1. **`scripts/ipam_live.py`**: leer por SSH/consola las direcciones reales de pfSense (`ifconfig`/`ipdump`) y compararlas con `ipam.json`; salir 1 si hay colisión.
2. Conectar eso a `boot_noc.sh` como **paso obligatorio** antes de arrancar clientes, y usar `set -e` o comprobar el código de salida.
3. Sustituir `start_clients.py` por la verdadera `tandas.py --start D`, y añadir **unidad de control de duplicados**: contar `vpcs` tras arrancar y abortar si son más de 10.
4. Corregir `check_expected_clients` para comparar contra `dispositivos` reales.
5. Añadir a `ipam.json` la lista de rangos de GNS3 que de verdad hay que evitar —no solo los de VirtualBox—: comprobé que el host tiene `192.168.99.100/24` y `10.102.56.118/22`, y que `10.102.56.0/22` figura como reservado en el mapa, pero hay que confirmar el prefijo real del Wi-Fi del campus (`10.102.58.0/22` según `07-Resumen-Final.md`) y no `10.102.56.0/22`. Falta también el rango de consolas de GNS3 (5000-5030 ya en uso) que `ipam.json` anota como "5000-10000".

---

## Qué NO está roto

- `configs/ipam.json` es un objetivo coherente: 16/16 OK, elimina la colisión uniendo em8-em17 en un bridge.
- Las 3 auditorías de la primera ejecución cubrieron configs, documentación y evidencias sin contradicciones entre sí.
- `tandas.py` es correcto en lo suyo (start/stop por API), incluida la exclusión de nodos `cloud` en `--stop-all`.

## Recomendación de orden

1. **Primero** la avería de los zombis (no depende del direccionamiento y es lo que hace que el ping falle).
2. **Después** liberar RAM y arrancar la tanda C.
3. **Solo entonces** aplicar el plan de direccionamiento (bridge0/bridge1) y construir `ipam_live.py` para que el arranque lo verifique.
