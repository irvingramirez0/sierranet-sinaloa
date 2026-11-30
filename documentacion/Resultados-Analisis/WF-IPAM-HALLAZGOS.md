# Diagnóstico del workflow `sierranet-ipam-audit` — 2026-11-28 13:47

## Qué se te pidió

> "Como son tantas cosas las que hay que asignar como direcciones IP, como firewalls… necesito un mapeo de cómo deberían tener asignadas cada uno de los dispositivos… todo, absolutamente todo… para que no colisionen; posterior a eso una verificación de cómo están asignadas… ¿en dónde podrían colisionar?… verificar si no hay IPs asignadas donde ya no se utilizan… para que en los arranques todo funcione a la perfección. En los scripts de arranque también verifica eso. También verifica que las IPs que estás asignando no estén reservadas, ya sea por GNS3, por pfSense, etcétera."

Ese prompt generó el workflow en dos ejecuciones: la primera (13:35) murió; la segunda (13:47) la cancelaste. Esto es lo que ambas produjeron, más lo que encontré yo fuera del workflow.

---

## Ejecución 1 (13:35–13:43) — abortada

**Causa raíz exacta**, tomada de la transcripción de la sesión:

```
API Error: 400 ... "This request carries 101 images in all;
deepseek-v4.1-flash-dedicated takes at most 100 per request,
earlier turns' images included."
```

El contexto acumuló **101 capturas de pantalla** (las evidencias `.png` del repo) y la petición fue rechazada. No fue un fallo de red ni de los agentes: fue un límite del modelo al reenviar imágenes de turnos anteriores.

**Cobertura real:**

| Fase | Estado |
|---|---|
| Auditoría `pfsense-y-cloudinit` | ✅ completa (20 078 B en journal) |
| Auditoría `docs-proyecto` | ✅ completa (15 379 B) |
| Auditoría `evidencia-y-topologia` | ✅ completa (13 665 B) |
| Auditoría `reservas-y-guias` | ❌ interrumpida sin devolver datos |
| Auditoría `scripts` | ❌ interrumpida sin devolver datos |
| Diseño (3 planes) | ❌ nunca arrancó |
| Síntesis ("DEFINITIVO") | ❌ nunca arrancó |

**Artefactos que sobrevivieron** (sin commitear): `configs/ipam.json` y `scripts/verify_ipam.py`.

---

## Lo que las 3 auditorías sí encontraron (hallazgos válidos)

1. **Colisión de IP real en pfSense**: `10.10.10.1/24` en **10 interfaces** (`em8`–`em17`) y `10.10.20.1/24` en **2** (`em18`/`em19`). El propio pfSense lo reporta.
2. **Pools DHCP duplicados**: las 10 interfaces sirven *el mismo* rango `10.10.10.100-200`; las 2 de negocios sirven `10.10.20.100-200`; sin ninguna reserva estática.
3. **Reservas fantasma**: `conf.php` declara 12 reservas por MAC indexadas bajo claves `lan10`/`lan20` **que no son interfaces**, así que **nunca se aplicaron**. `conf2.php` no define `staticmap`.
4. **IPs huérfanas** (documentadas, no implementadas): `10.10.50.1`/`10.10.50.0/24` (VLAN 50 de expansión), `10.10.30.254` (guía antigua), `10.10.30.250` (switch eliminado), `192.168.99.0/24` (MGMT sin `em5`).
5. **Claves lógicas reutilizadas con otro significado**: `opt5`/`opt6` eran WAN2/WAN3 en `conf.php` y son C-R03/C-R04 en `conf2.php`. `pfrule.php` —escrito para la era `conf.php`— sigue creando reglas en `opt1/wan/wan2/wan3`.
6. **Bug de firewall**: `pfrule.php` abre **`pass` desde `any` hacia `any`** en `lan`, `opt1`, `wan`, `wan2`, `wan3` (descr `ZABBIX_MON_LAN_ALL` y `ZABBIX_MON_OUT`). No filtra: deja pasar todo.
7. **VLAN 50 y troncal 802.1Q**: siguen en `conf.php` y en la documentación, pero no existen en la topología real (interfaces directas).
8. Contradicciones documentales: NMS como Rocky 8.10 vs Ubuntu 24.04; Grafana/ntopng desplegados vs "no instalables"; 10 hosts vs 9 enumerados.

---

## Lo que **ningún** workflow vio (verificado por mí, ahora)

### A. El direccionamiento no es la causa del fallo de los VPCS; los procesos zombis sí

Estado del proyecto en vivo, vía API de GNS3:

| Nodo | Status | Consola que reporta GNS3 | Puerto real del proceso VPCS |
|---|---|---|---|
| C-R01…C-R10 | `started` | 5014, 5007, 5018, 5010, 5012, 5015, 5019, 5023, 5029, 5030 | todos **distintos** |
| SRV-NMS | **`stopped`** | 5906 | — |
| SRV-SERVICIOS | **`stopped`** | 5905 | — |

Y `Get-CimInstance` da **20 procesos `vpcs.exe` para 10 nodos**, en parejas sobre los mismos puertos y los mismos sockets UDP:

```
5006 (×2)  5008 (×2)  5009 (×2)  5011 (×2)  5013 (×2)
5016 (×2)  5017 (×2)  5020 (×2)  5021 (×2)  5022 (×2)
```

Todos arrancados a las **13:17–13:18**; GNS3 dice `started` desde las 13:47. El socket UDP lo tiene el duplicado, así que **el tráfico de retorno no llega al proceso que GNS3 cree dueño del enlace**. Es la avería ya documentada en tu memoria `sierranet-apagon-recuperacion.md`: *"GNS3 deja dos procesos vpcs.exe por nodo y el socket UDP lo tiene el duplicado, así que el tráfico de retorno no llega. Cerrar y reabrir el proyecto los limpia, pero eso detiene también los QEMU: hay que rearmar las tandas A → C."*

**Consecuencia:** cambiar el direccionamiento (puente, /30, híbrido) **no arregla** el ping a los clientes mientras existan los duplicados. Es condición previa, no alternativa.

### B. El script de arranque invoca un archivo que no existe

`scripts/boot_noc.sh:100` ejecuta `python "$REPO/scripts/start_clients.py"`. Ese archivo **nunca existió en git** (`git log --all --diff-filter=D` vacío; única referencia: la propia línea 100). En cada arranque el paso 6 falla en silencio porque el script no usa `set -e`.

### C. `verify_ipam.py` no verifica el laboratorio

- Su modo `--live` depende de `scripts/_pf_ipdump.ps1`, que **no existe** → siempre cae en un aviso y omite la comprobación real.
- `check_expected_clients()` compara los clientes **contra sí mismos** (`check_expected_clients(rep, devices, clientes, clientes)`), así que ese chequeo pasa por construcción.
- `ipam.json` declara `bridge0 (em8-em17)`, un bridge que **pfSense no tiene configurado**. El mapa valida 16/16 pero describe un plan, no el estado real.

Aun así, el mapa es correcto como *objetivo*: elimina la colisión uniendo los puertos en un bridge por segmento.

### D. El propio verificador de entorno: reservados

`ipam.json` reserva bien `100.64.0.0/10`, `192.168.99.0/24`, `10.0.2.0/24`, `127/8`, `169.254/16`, multicast y reservado. **Falta verificar contra los rangos que GNS3/pfSense usan de verdad**: comprobé que el host tiene `192.168.99.100/24` en "Ethernet 2" (MGMT-HOST) y `10.102.56.118/22` en Wi-Fi. El rango `10.102.56.0/22` está en `ipam.json` como reservado, pero **la Wi-Fi real del host es `10.102.56.0/22`** — coincidencia que hay que confirmar antes de confiar en la lista.

### E. La RAM impide arrancar los servidores ahora

`15.63 GB` totales, **2.27 GB libres**. QEMU+vpcs+ubridge+gns3server = 2.15 GB. `SRV-SERVICIOS` (3 GB) + `SRV-NMS` (2–4 GB) **no caben**. Discord (~665 MB) y varias pestañas de Brave (~1.9 GB) son los mayores consumidores del host. Mientras no se liberen ~4 GB, ni el NMS ni los servicios pueden arrancar, y por tanto **no hay ping posible desde 10.10.30.10**.

---

## Veredicto

| Pregunta tuya | Respuesta |
|---|---|
| ¿Dónde colisionan las IPs? | `10.10.10.1` en 10 interfaces y `10.10.20.1` en 2; 10 pools DHCP idénticos; reservas nunca aplicadas |
| ¿Hay IPs donde ya no se usan? | Sí: `10.10.50.1`, `10.10.50.0/24`, `10.10.30.254`, `10.10.30.250`, `192.168.99.0/24`, `em1.10…em1.50` |
| ¿Los scripts de arranque verifican las IPs? | **No.** `start_clients.py` no existe; `tandas.py` no valida direccionamiento; `verify_ipam.py` no consulta el equipo |
| ¿Están evitados los rangos reservados? | Sí en el mapa; **no verificado** contra GNS3/pfSense en vivo |
| ¿Por qué no responden los clientes? | **No es solo el direccionamiento**: hay 20 procesos `vpcs` zombis y el NMS está apagado. El mapeo es necesario pero no suficiente |
