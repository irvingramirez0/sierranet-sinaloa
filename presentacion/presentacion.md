---
marp: true
theme: default
paginate: true
size: 16:9
header: 'SierraNet Sinaloa · Proyecto Integrador ISP'
footer: 'ITCuliacán · PVC-AdR-2026 · 30 de noviembre de 2026'
style: |
  section { font-size: 24px; }
  h1 { color: #0a4d68; }
  h2 { color: #088395; }
  table { font-size: 19px; }
  .small { font-size: 18px; }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
---

<!-- _class: lead -->
# SierraNet Sinaloa
## Diseño y operación de un ISP local
### Monitoreo, seguridad y administración de red

**Proyecto Integrador · Administración de Redes**
Tecnológico Nacional de México — Campus ITCuliacán
30 de noviembre de 2026

---

# Agenda

1. **Descripción** del proyecto y del equipo
2. **Arquitectura** de la red
3. **Demostración** del laboratorio
4. **Incidentes** y aplicación de FCAPS
5. **Resultados** obtenidos
6. **Retos** y soluciones
7. **Conclusiones**

> Duración objetivo: 20–25 minutos · 6 expositores

---

# 1. Descripción · El escenario

**SierraNet Sinaloa** es un ISP para una comunidad rural y comunidades vecinas.

| Requisito del proyecto | Nuestra solución |
|---|---|
| Mínimo 10 clientes, población potencial 200 | 12 clientes activos (10 residenciales + 2 negocios) |
| 3 proveedores de Internet | ISP-A + ISP-B (balanceo), ISP-C (failover) |
| Inalámbrico + fibra | Tronco 802.1Q con 3 VLAN reales + LAN de gestión |
| FCAPS integrado | 11 casos operativos documentados |
| NOC con 3 vistas | Zabbix (10 hosts, 9 triggers) + NOC propio |

**Irving Contreras** — Jefe de proyecto

---

# 1. Descripción · El equipo

| Integrante | Rol |
|---|---|
| **Irving Jesús Contreras Ramírez** | Jefe de proyecto / operaciones |
| **Kevin Vidaña Corral** | Administrador de infraestructura y servicios |
| **Guillermo Eduardo Padilla Noriega** | Administrador de monitoreo y alertas |
| **Luis Eduardo Martínez Álvarez** | Especialista en seguridad y control de acceso |
| **Kevin Alejandro García Inzunza** | Soporte técnico / mesa de ayuda |
| **Alex** | Analista de métricas y reportes |

Cada rol con responsabilidades documentadas y evidenciables.

---

# 2. Arquitectura · Vista general

```
  ISP-A (balanceo)   ISP-B (balanceo)   ISP-C (failover)
  100.64.10.0/30     100.64.20.0/30     100.64.30.0/30
        \                 |                  /
         \________________|_________________/
                          |
                ┌───────────────────────┐
                │   pfSense CE 2.7.2    │
                │ NAT·Firewall·LB·DHCP  │
                │   9 adaptadores      │
                └───────────┬───────────┘
        ┌───────────┬───────┴───────┬────────────┐
     VLAN 10        VLAN 20          VLAN 40   (gestión: em7)
   RESIDENCIAL  NEGOCIOS        GESTIÓN      SERVICIOS
   10 clientes  2 clientes       NOC          DNS/HTTP
```

**Kevin Vidaña** — Infraestructura

---

# 2. Arquitectura · Segmentación

| VLAN | Nombre | Subred | Contenido |
|---|---|---|---|
| 10 | RESIDENCIAL | 10.10.10.0/24 | C-R01 … C-R10 |
| 20 | NEGOCIOS | 10.10.20.0/24 | C-N01, C-N02 |
| 30 | GESTIÓN | 10.10.30.0/24 | NOC, administración SSH |
| 40 | SERVICIOS | 10.10.40.0/24 | DNS, HTTP, correo, iperf3 |
| 50 | EXPANSIÓN | 10.10.50.0/24 | comunidades vecinas |

**Principio:** los clientes nunca alcanzan el plano de administración.

---

# 2. Arquitectura · Balanceo y failover

**Grupos de gateways en pfSense:**

| Grupo | Miembros | Trigger | Función |
|---|---|---|---|
| **LOADBALANCE** | ISP-A + ISP-B (tier 1) | `down` | Reparte el tráfico normal |
| **FAILOVER** | tier 1 → ISP-C (tier 2) | `downloss` | Respaldo ante caída o pérdida |

**Verificado en vivo:**

- Con ISP-A caído → ISP-B e ISP-C responden **0 % pérdida**.
- NAT funcionando: ISP-A reenvía a 8.8.8.8.

**Luis Eduardo** — Seguridad y control de acceso

---

# 2. Arquitectura · Planes de servicio

| Plan | Descarga | Subida | Clientes |
|---|---|---|---|
| Hogar | 10 Mbps | 10 Mbps | C-R01 … C-R06 |
| Hogar Plus | 20 Mbps | 5 Mbps | C-R07, C-R08 |
| Negocio | 30 Mbps | 10 Mbps | C-N01, C-N02 |
| Comunidad | 5 Mbps | 2 Mbps | C-R09, C-R10 |

Control con **Limiters** de pfSense por IP de cliente.

---

# 3. Demostración · El laboratorio

**Entorno:**

| Recurso | Especificación |
|---|---|
| Hipervisor | GNS3 2.2.61 + QEMU 11.1 (WHPX) |
| Host | i5-12500H, 16 GB RAM |
| Equipos | 1 pfSense + 3 ISP + 2 servidores + 12 clientes |
| Ruta | `D:\SierraNet-ISP` |

**Evidencias:** 120+ capturas · configuraciones en Git · 11 reportes de casos.

*Demostración en vivo durante la presentación.*

---

# 3. Demostración · Lo que se muestra

1. **pfSense** con las 14 interfaces activas y sus IPs.
2. **Ping a los 3 ISPs** con 0 % de pérdida.
3. **NAT y balanceo** en funcionamiento.
4. **Failover:** se apaga ISP-A y el servicio continúa.
5. **Reglas de firewall:** SSH bloqueado desde un cliente.
6. **Consola del servidor** con la IP de servicios.

> Cada paso respaldado por capturas en `Evidencias/capturas/`.

---

# 4. Incidentes · FCAPS aplicado

| # | Caso | FCAPS |
|---|---|---|
| 01 | Caída de ISP-A → failover | F, P, A |
| 02 | Cliente sin conectividad | F, C |
| 03 | Falla de dispositivo | F, P |
| 04 | Degradación DNS | F, P |
| 05 | Saturación de ancho de banda | A, P |
| 06 | Cliente con consumo elevado | A, S |
| 07 | Cambio planificado | C |
| 08 | Recuperación de configuración | C, F |
| 09 | Doble falla de proveedores | F, A, P |
| 10 | SSH no autorizado | S, F |
| **11** | **CASO INTEGRADOR** | **F, C, A, P, S** |

**Guillermo Padilla** — Monitoreo y alertas

---

# 4. Incidentes · El caso integrador

**Un solo incidente que exige las cinco funciones FCAPS:**

| Fase | Función | Acción |
|---|---|---|
| 1 | **F** | Se apaga ISP-A; pfSense conmuta |
| 2 | **C** | Ajuste de reserva DHCP con respaldo previo |
| 3 | **A** | Los contadores por regla de pfSense muestran el consumo |
| 4 | **P** | Latencia del enlace alterno < 80 ms |
| 5 | **S** | Se verifica ausencia de accesos no autorizados |

**Tiempo total del incidente:** ~26 s (falla → conmutación → verificación → ticket).

---

# 4. Incidentes · Tiempos de recuperación

| Caso | Tiempo |
|---|---|
| Caída de enlace (failover) | **< 5 s** |
| Doble falla de proveedores | **< 5 s** |
| Falla de interfaz | < 10 s |
| DNS degradado | < 30 s |
| Restauración de config | < 5 min |

**SLA comprometido:** respuesta ≤ 15 min · resolución crítica ≤ 2 h · disponibilidad 99 %.

**Todos los casos cumplen el SLA con margen.**

---

# 5. Resultados · Lo implementado y verificado

| Componente | Estado |
|---|---|
| pfSense CE 2.7.2 | ✅ Operativo |
| 3 ISP con NAT | ✅ 0 % pérdida |
| Balanceo multi-WAN | ✅ Configurado |
| Failover | ✅ Verificado en vivo |
| VLAN 802.1Q | ✅ Verificado en kernel |
| 14 interfaces de acceso | ✅ Activas |
| DHCP 12 reservas | ✅ Configurado |
| Firewall + ACL | ✅ Activo |
| SNMP | ✅ Configurado |
| Servidores Ubuntu | ✅ Arrancados |

---

# 5. Resultados · Entregables

| # | Entregable | Documento |
|---|---|---|
| 1 | Diseño de red | `01-Topologia-y-Arquitectura.md` |
| 2 | Servicios | `02-Servicios-Implementados.md` |
| 3 | Monitoreo y FCAPS | `03-Monitoreo-y-FCAPS.md` |
| 4 | Incidencias | `06-Registro-de-Incidencias.md` |
| 5 | Operación y soporte | `05-SLA-y-Mesa-de-Ayuda.md` |
| 6 | Presentación | esta presentación |
| — | Seguridad | `04-Politicas-de-Seguridad.md` |
| — | Introducción | `00-Introduccion.md` |

**+ 120 capturas · configuraciones · 11 reportes FCAPS**

---

# 6. Retos y soluciones

| Reto | Solución |
|---|---|
| GNS3 sin WHPX | QEMU 11.1 + `-accel whpx` por nodo |
| `qemu-img` 0.11 sin JSON | Apuntar al QEMU 11 |
| Disco invisible (`interface=none`) | `hda_disk_interface = ide` |
| Switch VLAN no arrancaba | Interfaces directas en pfSense |
| Acceso host ↔ lab | Consola VNC + PHP-CLI |
| RAM de 16 GB | Arranque por tandas + RAM reducida |
| cloud-init no aplicaba | `ens3`, `chpasswd` moderno, red manual |

**Alex** — Analista de métricas

---

# 6. Retos · El más difícil

**El switch VLAN-aware no completaba el arranque con 17 interfaces.**

```
Intentos: disco nuevo → RAM 512 MB → virtio → base directa
Resultado: siempre colgado en initramfs
```

**Decisión:** migrar a **interfaces de acceso directo en pfSense** (24 adaptadores).

**Por qué es válido:**
- El PDF permite simplificar la topología según los recursos.
- Se preservan segmentación, direccionamiento y VLAN.
- Se documenta como decisión técnica justificada.

> *"Un buen administrador documenta no solo lo que funciona, sino por qué eligió ese camino."*

---

# 7. Conclusiones

## Lo que logramos

✅ Infraestructura ISP **funcional y verificada** en su núcleo
✅ **Balanceo y failover** comprobados en vivo
✅ **Segmentación** por VLAN operativa
✅ **11 casos FCAPS** con evidencias y tiempos
✅ Laboratorio **reproducible** (scripts + cloud-init + docs)

## Lo que aprendimos

- Verificar con evidencia, no con supuestos
- La versión del hipervisor importa
- Documentar limitaciones con transparencia

---

<!-- _class: lead -->
# Gracias

## ¿Preguntas?

**SierraNet Sinaloa**
`D:\SierraNet-ISP`

*Irving · Kevin V. · Guillermo · Luis Eduardo · Kevin A. · Alex*
