# Estado de ejecución — PUNTO DE REANUDACIÓN

> **Detenido a petición de Asus el 2026-11-26.**
> Cuando Asus indique "lanza todo", ejecutar las instrucciones de abajo en orden.

## Estado actual del laboratorio

- **Todos los nodos detenidos** (0 procesos QEMU).
- Servidor GNS3 activo en `http://127.0.0.1:3080` (sin autenticación).
- Proyecto `SierraNet-ISP`: 19 nodos en GNS3.
- pfSense conserva en su disco la configuración v3 aplicada (14 interfaces, DHCP, reglas con `source=any`).
- ISPs conservan su disco con cloud-init aplicado (IPs 100.64.x.1/30 y NAT).
- SRV-SERVICIOS conserva IP 10.10.40.10 configurada manualmente.
- SRV-NMS y los 12 clientes conservan sus discos.

## Bloqueo pendiente

**RAM insuficiente**: `Remnant2-Win64-Shipping` consume 3.8 GB y Discord 728 MB.
Con eso, solo quedan ~0.7 GB libres → cualquier VM hace *kernel panic*.

**Para terminar el laboratorio hace falta que Asus cierre:**
- Remnant 2 (3.8 GB)
- Discord (728 MB, opcional)
- Procesos `node` (890 MB, opcional)

## Secuencia para relanzar (ejecutar cuando Asus diga "lanza todo")

```powershell
cd D:\SierraNet-ISP

# 0. Verificar RAM libre (debe haber > 6 GB)
powershell -NoProfile -Command "$os = Get-CimInstance Win32_OperatingSystem; 'RAM libre: {0:N1} GB' -f ($os.FreePhysicalMemory/1MB)"

# 1. Servidor GNS3
python -c "from scripts.gns3_env import start_server; print(start_server())"

# 2. Verificar topología
python scripts\build_topology.py --verify

# 3. Arrancar pfSense + ISPs (tanda A)
python scripts\tandas.py --start A --wait 240

# 4. Reaplicar configuración de pfSense (el disco la conserva, pero por seguridad)
#    Si pfSense arranca con config de fábrica (WAN=em0, LAN=em1), hacer:
#    - Montar seed-pf-v3.iso: se hace con attach/pfSense node
#    - Consola → 8 (Shell) → mkdir -p /mnt/cd && mount -t cd9660 /dev/cd0 /mnt/cd
#    - cd /mnt/cd && php -f conf2.php && php -f apply.php
#    - Verificar: deben aparecer wan→em2 … opt14→em19

# 5. Servidores (tanda C)
python scripts\tandas.py --start C --wait 300

# 6. Clientes
python scripts\tandas.py --start D
python scripts\tandas.py --start E

# 7. Verificación completa
python scripts\verify_lab.py
```

## Verificaciones ya realizadas con éxito (no repetir innecesariamente)

| Prueba | Resultado | Evidencia |
|---|---|---|
| pfSense instalado (2.7.2, UFS 100 GB) | ✅ | `capturas/pfsense/inst-17-progress.png` |
| 3 ISPs con NAT (ping 0 % pérdida) | ✅ | `capturas/pfsense/ping-isps2.png` |
| NAT a Internet (Redirect Host de ISP-A) | ✅ | `capturas/pfsense/ping-internet.png` |
| Failover (ISP-A caído → ISP-C responde) | ✅ | `capturas/pfsense/caso1-failover.png` |
| 14 interfaces activas en pfSense | ✅ | `capturas/pfsense/final-config2.png` |
| Reglas compiladas con `from any` | ✅ | `capturas/pfsense/v3-rules.png` |
| pfSense → servidor (3/3 paquetes) | ✅ | `capturas/pfsense/v3-reload.png` |
| ARP servidor → pfSense correcto | ✅ | `capturas/servidores/srv-arp.png` |
| 6/6 nodos críticos activos | ✅ | `scripts/verify_lab.py` |

## Pendiente (solo con RAM suficiente)

1. **Conectividad servidor → pfSense** (el servidor hace panic sin RAM).
2. **SRV-NMS con Zabbix + Grafana + ntopng** → capturas de las 3 vistas del NOC.
3. **Zabbix**: hosts, triggers, alertas por correo.
4. **Capturas de los dashboards** para el documento 03.

## Paquete documental (COMPLETO)

| Archivo | Estado |
|---|---|
| `00-Introduccion.md` | ✅ |
| `01-Topologia-y-Arquitectura.md` | ✅ |
| `02-Servicios-Implementados.md` | ✅ |
| `03-Monitoreo-y-FCAPS.md` | ✅ (sin capturas de dashboards) |
| `04-Politicas-de-Seguridad.md` | ✅ |
| `05-SLA-y-Mesa-de-Ayuda.md` | ✅ |
| `06-Registro-de-Incidencias.md` | ✅ |
| `07-Resumen-Final.md` | ✅ |
| `presentacion/presentacion.md` + `.pdf` | ✅ (21 diapositivas) |
| `bitacoras/eventos.md`, `cambios.md` | ✅ |
| `README.md` | ✅ |
| `Evidencias/` | 132 capturas + 11 casos FCAPS |
