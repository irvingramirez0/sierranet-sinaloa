# Documentación de origen — Proyecto Integrador (PVC-AdR-2026)

Material de trabajo previo al laboratorio: el enunciado del curso, su extracción
a texto y las auditorías que se hicieron sobre el entorno antes de reconstruirlo
en este repositorio.

Esta carpeta **no es la fuente de verdad del proyecto**. La fuente de verdad
técnica es [`ESQUEMA.md`](../ESQUEMA.md) en la raíz, y el estado operativo está
en [`ESTADO-Y-REANUDACION.md`](../ESTADO-Y-REANUDACION.md).

## Contenido

| Archivo | Qué es |
|---|---|
| `PVC-AdR-2026-Proyecto-Integrador.pdf` | Enunciado oficial del proyecto integrador de AulaDigital (ITCuliacán). Define alcance, FCAPS y entregables. |
| `proyecto_texto.txt` | Extracción a texto del PDF anterior, para búsqueda e indexación. |
| `auditoria-sierranet.html` | Auditoría visual del estado del laboratorio, publicada como página. |

### `Resultados-Analisis/`

Auditorías ejecutadas el 28 de noviembre de 2026 contra el laboratorio GNS3:

| Archivo | Qué documenta |
|---|---|
| `AUDITORIA-FUNCIONAL-2026-11-28.md` | Qué era real, qué sobraba y qué rompía el ICMP. Verificada en vivo sobre la consola de pfSense. |
| `ESTADO-OPERATIVO-Y-BLOQUEOS.md` | Estado de los 20 nodos y los tres bloqueantes: procesos `vpcs` zombis, RAM insuficiente y el arranque sin verificación de IPs. |
| `PLAN-IPAM-DEFINITIVO.md` | Mapa de direccionamiento IP con evidencia de pfSense y del kernel. |
| `WF-IPAM-HALLAZGOS.md` | Diagnóstico del workflow de auditoría de direccionamiento. |
| `WF-AUDITORIAS.md` | Observaciones crudas del agente de auditoría, contrastando documentación contra el volcado real de pfSense. |
| `build_seed_iso.py`, `extract_wf_obs.py` | Scripts auxiliares de esas auditorías. |
| `pf_*.png`, `pf_check*.png` | Capturas de evidencia tomadas de la consola de pfSense. |

### `juez_cap/`

Capturas de pantalla y sus salidas de texto (`_finalN.txt`, `pf-*.png`, `nms-*.png`,
`srv-live.png`) que sirvieron como evidencia de verificación durante el juicio
contra el laboratorio. Incluye `cmds_pf.txt` con los comandos aplicados a pfSense.

## Notas

- Las rutas `D:/SierraNet-ISP/...` que aparecen dentro de estos documentos son
  las referencias originales del laboratorio en el equipo donde se auditaron.
  En este repositorio el contenido equivalente vive en las carpetas de la raíz
  (`scripts/`, `configs/`, `docs/`, `Evidencias/`).
- Las auditorías son un registro fechado. Donde dicen que algo está roto puede
  ya estar resuelto; contrasta siempre contra `ESTADO-Y-REANUDACION.md`.
