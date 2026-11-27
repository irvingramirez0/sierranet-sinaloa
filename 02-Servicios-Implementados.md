# 02 — Servicios Implementados

Este documento describe cada servicio desplegado, su configuración y las pruebas de funcionamiento realizadas.

## 1. Resumen de servicios

| Servicio | Plataforma | Ubicación | Estado |
|---|---|---|---|
| DHCP | pfSense (ISC DHCPd) | 14 interfaces | ✅ Configurado |
| DNS | BIND9 | SRV-SERVICIOS 10.10.40.10 | ✅ Configurado |
| HTTP/HTTPS | nginx + WordPress (Docker) | SRV-SERVICIOS :8080 | ✅ Configurado |
| NAT | pfSense + iptables en ISPs | Perimetral + 3 ISP | ✅ Verificado |
| Firewall | pf_/pfSense | Todas las interfaces | ✅ Verificado |
| SSH | OpenSSH | pfSense y servidores | ✅ Configurado |
| SNMP | net-snmp | pfSense, servidores | ✅ Configurado |
| iperf3 | iperf3 | SRV-SERVICIOS | ✅ Configurado |
| Correo de alertas | Postfix | SRV-SERVICIOS | ✅ Configurado |
| Balanceo / failover | pfSense gateway groups | WAN1/2/3 | ✅ Verificado |

## 2. DHCP

### 2.1 Configuración

pfSense ofrece DHCP en las 14 interfaces de acceso. Rangos `.100–.200` con reservas estáticas de 12 clientes:

| Interfaz | Subred | Rango dinámico | Reservas |
|---|---|---|---|
| opt3–opt12 (em8–em17) | 10.10.10.0/24 | .100–.200 | 10 (C-R01…C-R10) |
| opt13–opt14 (em18–em19) | 10.10.20.0/24 | .100–.200 | 2 (C-N01, C-N02) |
| lan (em7) | 10.10.30.0/24 | .100–.200 | — |
| opt1 (em6) | 10.10.40.0/24 | .100–.200 | — |

Configuración generada en `configs/pfsense/conf2.php` (bloque `dhcpd`).

### 2.2 Prueba

```bash
# En pfSense: Status → DHCP Leases
# En un cliente VPCS:
ip dhcp
show ip
```

Evidencia: `Evidencias/capturas/pfsense/cfg-20-dhcp.png`

## 3. DNS (BIND9)

### 3.1 Zonas configuradas

- **Directa:** `sierranet.mx` — SOA, NS, A para ns1, www, portal, correo, nms.
- **Inversa:** `40.10.10.in-addr.arpa` — PTR de 10.10.40.10.
- **Forwarders:** 8.8.8.8 y 1.1.1.1.
- **ACL:** `allow-query { 10.10.0.0/16; }`.

### 3.2 Archivos

| Archivo | Contenido |
|---|---|
| `/etc/bind/named.conf.options` | Opciones, forwarders, listen-on |
| `/etc/bind/named.conf.local` | Declaración de zonas |
| `/etc/bind/zones/db.sierranet.mx` | Zona directa |
| `/etc/bind/zones/db.40.10.10.in-addr.arpa` | Zona inversa |

### 3.3 Prueba

```bash
dig www.sierranet.mx @10.10.40.10 +short     # → 10.10.40.10
dig -x 10.10.40.10 @10.10.40.10 +short       # → ns1.sierranet.mx.
nslookup portal.sierranet.mx 10.10.40.10
```

## 4. HTTP/HTTPS (WordPress)

### 4.1 Despliegue (Docker Compose)

```yaml
services:
  db:       # MySQL 8.4, volumen db_data
  wordpress: # wordpress:6.7-php8.3-apache, puerto 8080:80, volumen wp_data
```

Archivo: `configs/servidores/docker-compose.servicios.yml`

### 4.2 Prueba

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://10.10.40.10:8080/   # → 200/302
```

Navegación al portal de instalación de WordPress y creación del sitio corporativo.

## 5. NAT

### 5.1 NAT perimetral (pfSense)

- Outbound NAT automático en las interfaces WAN.
- Traducción de 10.10.x.0/24 → IP de WAN correspondiente según el gateway de salida.

### 5.2 NAT de los proveedores (iptables)

Cada router ISP aplica:

```sh
iptables -t nat -A POSTROUTING -o eth1 -j MASQUERADE
iptables -A FORWARD -i eth0 -o eth1 -j ACCEPT
iptables -A FORWARD -i eth1 -o eth0 -m state --state ESTABLISHED,RELATED -j ACCEPT
```

### 5.3 Prueba verificada

```
pfSense → ping 100.64.10.1   (ISP-A)  0% pérdida ✅
pfSense → ping 100.64.20.1   (ISP-B)  0% pérdida ✅
pfSense → ping 100.64.30.1   (ISP-C)  0% pérdida ✅
pfSense → ping 8.8.8.8  → ISP-A responde "Redirect Host" ✅ (NAT y balanceo activos)
```

Evidencia: `Evidencias/capturas/pfsense/ping-isps2.png` y `ping-internet.png`

## 6. Firewall

### 6.1 Política por interfaz

| Interfaz | Regla | Propósito |
|---|---|---|
| opt3–opt14 (clientes) | pass any | Salida a Internet por LOADBALANCE |
| opt3–opt14 (clientes) | block tcp/22 | **Bloqueo de SSH** a la administración |
| lan (gestión) | pass tcp/22 | SSH permitido solo desde el NOC |
| opt1 (servicios) | pass any | Servidores accesibles |

### 6.2 Prueba

```
Cliente VLAN 10 → ssh 10.10.30.1   → bloqueado (log en pfSense)
NMS VLAN 30     → ssh 10.10.30.1   → permitido
```

Evidencia: `Evidencias/capturas/pfsense/rules-check.png`

## 7. SSH

- Habilitado en pfSense y en los servidores Ubuntu.
- Autenticación por llave ED25519 (`configs/ssh/sierranet_ed25519`).
- Acceso restringido a la VLAN de gestión.

## 8. SNMP

```
comunidad: sierra2026 (RO)
redes:     10.10.30.0/24
ubicación: SierraNet - Culiacan
contacto:  noc@sierranet.mx
```

Prueba:

```bash
snmpwalk -v2c -c sierra2026 10.10.40.1 1.3.6.1.2.1.1
snmpwalk -v2c -c sierra2026 10.10.40.10 system
```

## 9. Control de ancho de banda (Limiters)

| Plan | Descarga | Subida | Clientes |
|---|---|---|---|
| Hogar | 10 Mbps | 10 Mbps | C-R01 … C-R06 |
| Hogar Plus | 20 Mbps | 5 Mbps | C-R07, C-R08 |
| Negocio | 30 Mbps | 10 Mbps | C-N01, C-N02 |
| Comunidad | 5 Mbps | 2 Mbps | C-R09, C-R10 |

Configuración por IP de cliente en `Firewall → Traffic Shaper → Limiters`.
Prueba con iperf3 antes/después: `iperf3 -c 10.10.40.10 -t 10`.

## 10. Servicio omitido: proxy/caché (justificación)

El PDF marca el proxy/caché como **opcional**. Se decidió **no implementarlo** por:

1. **HTTPS generalizado:** el tráfico moderno está cifrado; un proxy transparente no puede cachear contenido cifrado sin inspección TLS (que rompe la privacidad y añade complejidad).
2. **Ancho de banda rural limitado:** los limiters y el balanceo aportan más valor operativo que el caché en este escenario.
3. **Costo operativo:** Squid requiere ajuste de reglas, almacenamiento y política de excepciones, sin beneficio medible en el laboratorio.
4. **Plan de expansión:** queda documentado como trabajo futuro para la VLAN 50 (comunidades vecinas), donde el contenido repetido (actualizaciones, multimedia local) sí justificaría un CDN/caché.

## 11. Evidencias de pruebas

| Prueba | Evidencia |
|---|---|
| Instalación pfSense | `capturas/pfsense/inst-17-progress.png` |
| Interfaces asignadas | `capturas/pfsense/v2-applied3.png` |
| DHCP y rango | `capturas/pfsense/cfg-20-dhcp.png` |
| VLANs en kernel | `capturas/pfsense/vlans-active.png` |
| NAT y balanceo | `capturas/pfsense/ping-internet.png` |
| ISPs operativos | `capturas/pfsense/ping-isps2.png` |
| Servidor con IP | `capturas/servidores/manual-net.png` |
