# Documentos retirados

Todo lo que hay aquí describe un esquema **anterior** al vigente y se conserva
solo como historial. **No lo uses como referencia.**

El esquema vigente es `ESQUEMA.md` en la raíz del proyecto.

| Archivo | Por qué se retiró |
|---|---|
| `2026-11-26-sierranet-isp-design.md` | Arquitectura de bridges, VLAN 30 de gestión y 50 de expansión, troncal em1, ntopng dentro del laboratorio |
| `2026-11-26-sierranet-isp-implementation.md` | Plan de esa misma arquitectura |
| `MAESTRO-direccionamiento-historico.md` | Selección del MAESTRO de direccionamiento; usaba el formato de limiters incorrecto (`<queue><pipe>`) y afirmaba que `write_config()` está roto en pfSense 2.7.2 |

Los restos de código de esos esquemas están en `configs/pfsense/retirados/`
(PHP que escriben con las interfaces v1 y `config-v2.xml`) y en
`scripts/retirados/` (`t_*.py` sueltos y consolas telnet que el nodo no tiene).
Tampoco se usan como referencia: el camino de configuración vigente es
`gen_pfsense_config.py` → `pf_apply_config.py`.
