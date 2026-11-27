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
