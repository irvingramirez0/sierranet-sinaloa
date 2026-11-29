# Bitácora de cambios — SierraNet Sinaloa

> Cada cambio relevante en la infraestructura, con aprobación, resultado y rollback disponible.

| # | Fecha | Cambio | Solicitó | Aprobó | Resultado | Rollback |
|---|---|---|---|---|---|---|
| 1 | 2026-11-26 | Mover imágenes/proyectos de GNS3 de C: a D: | Kevin Vidaña | Irving | ✅ Aplicado | `configs/gns3_server.ini.bak` |
| 2 | 2026-11-26 | Deshabilitar autenticación del servidor GNS3 | Kevin Vidaña | Irving | ✅ Aplicado | Re-habilitar `auth=True` |
| 3 | 2026-11-26 | Instalar QEMU 11.1 y configurar `-accel whpx` | Kevin Vidaña | Irving | ✅ Aplicado | Quitar `options` por nodo |
| 4 | 2026-11-26 | `[Qemu] enable_hardware_acceleration = False` | Kevin Vidaña | Irving | ✅ Aplicado | Borrar la sección |
| 5 | 2026-11-26 | `hda_disk_interface = ide` en todos los nodos | Kevin Vidaña | Irving | ✅ Aplicado | Volver a `none` |
| 6 | 2026-11-26 | Asignación de interfaces pfSense (WAN=em2, LAN=em1) | Kevin Vidaña | Irving | ✅ Aplicado | Reasignar por consola |
| 7 | 2026-11-26 | VLANs 802.1Q sobre el troncal | Kevin Vidaña | Irving | ✅ Aplicado | Ejecutar `conf2.php` |
| 8 | 2026-11-26 | **Eliminar switch SW-CORE y migrar a interfaces directas** | Kevin Vidaña | Irving | ✅ Aplicado y verificado | Recrear nodo con `build_topology.py` |
| 9 | 2026-11-26 | 14 interfaces de acceso directo en pfSense | Kevin Vidaña | Irving | ✅ Aplicado | Restaurar `config.xml` previo |
| 10 | 2026-11-26 | Reducir RAM por nodo (pfSense 1 GB, ISP 192 MB) | Kevin Vidaña | Irving | ✅ Aplicado | Subir `ram` por nodo |
| 11 | 2026-11-26 | Corregir cloud-init: `eth0`→`ens3` | Kevin Vidaña | Irving | ✅ Aplicado | Revertir el YAML |
| 12 | 2026-11-26 | `chpasswd` en formato moderno (`users:`) | Kevin Vidaña | Irving | ✅ Aplicado | Revertir el YAML |
| 13 | 2026-11-26 | Contraseña `sierra2026` para sierra y root | Kevin Vidaña | Irving | ✅ Aplicado | Cambiar en el seed |

## Procedimiento aplicado

```
Solicitud → Aprobación (Irving) → Respaldo (config.xml / .bak)
→ Ventana → Ejecución (script PHP/CLI) → Verificación
→ Registro (esta bitácora + commit Git) → Rollback si falla
```

## Commits asociados

| Commit | Contenido |
|---|---|
| `chore: servidor GNS3 headless sin auth, rutas en D:` | Cambios 1 y 2 |
| `docs: verificación de aceleración QEMU y decisión de binario` | Cambio 3 |
| `feat: constructor de topología GNS3 vía API` | Topología base |
| `feat: pfSense configurado por PHP-CLI` | Cambios 7 |
| `feat: pfSense v2 sin switch` | Cambios 8 y 9 |
| `fix: contraseña sierra/sierra2026` | Cambio 13 |

## Pendiente de aprobación (trabajo futuro)

| Cambio propuesto | Riesgo | Ventana sugerida |
|---|---|---|
| Recuperar el switch VLAN-aware | Medio | Próxima sesión |
| Desplegar NOC completo en SRV-NMS | Bajo | Próxima sesión |
| Implementar proxy/caché (VLAN 50) | Medio | Post-entrega |

---

## Cambio 14 — Auditoría de arquitectura y rediseño v2 (2026-11-28)

**Solicitud:** revisar por qué el laboratorio no funciona de forma fiable y
replantear la arquitectura, con prioridad absoluta a que se pueda demostrar en vivo.

**Aprobación:** Irving (28-nov-2026). Decisiones D1–D9 registradas en la
especificación `docs/superpowers/specs/2026-11-28-arquitectura-v2-design.md`.

**Respaldo previo:** `respaldos/2026-11-28/` con el `.gns3`, `ipam.json`,
`reservas.csv`, `noc.py` y `bridge3.php`.

### Qué se encontró (auditoría medida, no estimada)

| Hallazgo | Evidencia |
|---|---|
| Solo 6 de 20 nodos arrancados y 0 conectividad | `ping` 100 % pérdida a cliente, gateway y WAN |
| 20 procesos `vpcs` huérfanos + 17 `ubridge` | `Get-Process`, ~405 MB liberados al cerrar el proyecto |
| 0 reglas de firewall cargadas | `pfctl -sr \| wc -l` = 0 por nombres con guion |
| Ninguna VLAN real | `$config['vlans'] = []`; se usaban bridges |
| Ningún limiter | `$config['limiters']` vacío |
| Ninguna reserva DHCP estática | `staticmap` vacío |
| Ningún `config.xml` respaldado | Cero copias en el repositorio |
| La topología no estaba versionada | `.gitignore` excluía `gns3/projects/` |
| Grafana no instalado, sin imágenes Docker | `downloads/` solo tenía el appliance Zabbix |

### Cambios ejecutados en esta sesión

1. **Limpieza (archivado, no borrado):** 6 scripts PHP peligrosos a
   `configs/pfsense/retirados/`, 2 scripts de VPCS a `scripts/retirados/`, 12 ISOs
   `seed-pf-*` a `gns3/images/retiradas/`, `.tmpk/` y `.tmp_pfrecover/` eliminados.
2. **`.gitignore`:** ahora versiona el `.gns3` (la topología) y excluye `cap/` y los
   `qcow2` de respaldo.
3. **`boot_noc.sh`:** ya no aborta si hay más de 10 procesos `vpcs`. La premisa era
   falsa: GNS3 lanza 2 por nodo, uno para el socket UDP y otro para la consola.
4. **`noc.py`:** corregida la IP de pfSense (`10.10.40.1` → `10.10.30.1`) y los
   nombres de interfaz con guion.
5. **`ipam.json`:** modelo v2 con `SW-CORE` y VLAN 10/20/40. Validado 17/17 OK.
6. **`verify_ipam.py`:** acepta dispositivos sin IP de gestión (switch L2).
7. **`pfsense-v2.php`:** configuración completa e idempotente. Cuatro defectos
   encontrados y corregidos en su propia revisión: `block` después de `pass`,
   `descr` duplicado, gateways borrados con el grupo aún referenciándolos, y
   `block` sin `protocol tcp`.
8. **Documentos 01–07, guías y README:** corregidos para distinguir lo verificado de
   lo declarado, con avisos donde había afirmaciones falsas.

### Verificación realizada

| Prueba | Resultado |
|---|---|
| Sintaxis PHP de `pfsense-v2.php` | ✅ 0 errores (parser phply) |
| Sintaxis de `boot_noc.sh` | ✅ `bash -n` limpio |
| `verify_ipam.py` sobre el IPAM v2 | ✅ 17 OK, 0 avisos, 0 errores |
| `pf_verify_config.py` con XML conforme | ✅ 9 OK, 0 fallos |
| `pf_verify_config.py` con `descr` con guion | ✅ detecta y devuelve exit 1 |
| Procesos tras cerrar el proyecto | ✅ 0 `vpcs`, 0 `ubridge`, 0 `qemu` |

### Rollback

`git revert` del commit + restaurar `respaldos/2026-11-28/`. El `.gns3` original
está íntegro en ese directorio.

### Pendiente (no ejecutado todavía)

Implementar en el laboratorio: `SW-CORE`, VLANs, limiters, recrear SRV-SERVICIOS,
reparar SRV-NMS, Grafana. Requiere el juego cerrado y ~5 GB de RAM libre.
