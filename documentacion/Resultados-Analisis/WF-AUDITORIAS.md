## Agente a36362fdaea3beef7

**Fuente:** D:/SierraNet-ISP/configs/clientes/reservas.csv (leído completo); D:/SierraNet-ISP/docs/guia-isps.md, guia-pfsense.md, guia-switch.md, guia-topologia-gns3.md (leídos completos); D:/SierraNet-ISP/configs/ipam.json; D:/SierraNet-ISP/00-Introduccion.md a 07-Resumen-Final.md; D:/SierraNet-ISP/ESTADO-Y-REANUDACION.md; D:/SierraNet-ISP/configs/pfsense/{conf.php,conf2.php,ipmap.php,ipdump.php,conf-zabbix.php,pfrule.php}; D:/SierraNet-ISP/configs/cloudinit/user-data-{isp-a,isp-b,isp-c,nms,servicios,switch,alpine-base}.yaml; D:/SierraNet-ISP/scripts/{templates.py,clients.py,verify_ipam.py,nms_nic.py,zabbix_provision.py,boot_noc.sh,pf_recover.sh}; D:/SierraNet-ISP/configs/servidores/{noc.py,diag.py}; D:/SierraNet-ISP/configs/switch/{setup-switch.sh,setup-vlan-switch.sh}; D:/SierraNet-ISP/bitacoras/{eventos.md,cambios.md}; D:/SierraNet-ISP/Evidencias/reportes/VERIFICACION-FINAL.txt. Comparado contra el volcado ipdump.php del estado real de pfSense aportado en la tarea.

**Observaciones:**

CONTRADICCIONES Y HUÉRFANOS (documentación vs volcado real de pfSense)

1) El «16 OK / 0 avisos / 0 errores» valida el PLAN, no la VM. D:/SierraNet-ISP/configs/ipam.json:47-53 declara opt3=bridge0 (em8–em17) y opt13=bridge1 (em18–em19), pero el volcado real no tiene bridges: opt3..opt12 llevan cada una 10.10.10.1/24 y opt13/opt14 cada una 10.10.20.1/24. D:/SierraNet-ISP/scripts/verify_ipam.py:181-195 solo consulta pfSense si existe scripts/_pf_ipdump.ps1, que NO existe (aviso en :184-185), así que omite la comparación en vivo.

2) La colisión nace de la config vigente: D:/SierraNet-ISP/configs/pfsense/conf2.php:19-28 asigna la MISMA IP 10.10.10.1 a opt3..opt12 y :29-30 la misma 10.10.20.1 a opt13/opt14; el propio D:/SierraNet-ISP/configs/pfsense/ipdump.php:6-10 advierte que eso «rompe el enrutamiento de forma silenciosa». Los entregables lo presentan sin marcarlo: D:/SierraNet-ISP/01-Topologia-y-Arquitectura.md:51 («10.10.10.1 (em8–em17)»), :131-132; D:/SierraNet-ISP/02-Servicios-Implementados.md:28-29; y D:/SierraNet-ISP/Evidencias/reportes/VERIFICACION-FINAL.txt:12-15 imprime opt3/opt4/… con la misma 10.10.10.1/24 como verificación exitosa.

3) Reservas DHCP: D:/SierraNet-ISP/docs/guia-pfsense.md:95-110, 01-Topologia-y-Arquitectura.md:65-80, 02-Servicios-Implementados.md:24 y 07-Resumen-Final.md:15 documentan 12 reservas MAC→IP; el pfSense real no tiene NINGUNA («ninguna» en el volcado) y conf2.php:89-101, la config vigente, no define staticmap. Solo existieron en la v1 (D:/SierraNet-ISP/configs/pfsense/conf.php:103-145). Las IP .101-.110 y .101/.102 no figuran en la config real; los VPCS las llevan estáticas por D:/SierraNet-ISP/scripts/clients.py:84-97.

4) Pools duplicados: conf2.php:91-94 y 02-Servicios-Implementados.md:28-29 asignan literalmente .100-.200 a cada una de las 10 interfaces residenciales; el estado real son 10 pools 10.10.10.100-200 idénticos y 2 pools 10.10.20.100-200, sin reservas que los diferencien.

5) D:/SierraNet-ISP/docs/guia-pfsense.md describe la generación v1 y contradice el estado final: :25-28 asigna WAN=em0, WAN2=em1, WAN3=em2, LAN=em3; :34-37 y :44 usan 10.10.30.254/24 y https://10.10.30.254. El real es WAN=em2/em3/em4 y em7=10.10.30.1 (conf2.php:38-53; 01:125-130). 10.10.30.254 no aparece en ninguna otra config ni en ipam.json: es IP huérfana.

6) VLANs y VLAN 50: guia-pfsense.md:50-54,64, 01:55, 00-Introduccion.md:90 y presentacion/presentacion.md:104 documentan 5 VLAN 802.1Q con LAN50 10.10.50.1/24 y pools .100-.200 en las 5 (guia-pfsense.md:89). 03-Monitoreo-y-FCAPS.md:234 y 07-Resumen-Final.md:13 afirman «em1.10/em1.30 activas». Sin embargo conf2.php:34 borra $config['vlans'], el volcado real no muestra ninguna VLAN ni em1, y ipam.json:93-94 marca 10.10.50.0/24 y 10.10.50.1 como obsoletas. 10.10.50.1 solo está definido en conf.php:45,128 (config v1).

7) em5/MGMT: 01-Topologia-y-Arquitectura.md:128 asigna em5=192.168.99.0/24; 05-SLA-y-Mesa-de-Ayuda.md:95 ubica 192.168.99.0/24 en el nodo cloud MGMT-HOST; bitacoras/eventos.md:26 lo menciona. conf2.php:5 lo cita en un comentario («em5=MGMT(lab)») pero no lo define (interfaces en :17-58) y el volcado real NO tiene em5. ipam.json:12 lo describe como VirtualBox Host-Only. Rango documentado en dos dispositivos distintos y ausente de la config real.

8) Conteo de interfaces contradictorio: guia-topologia-gns3.md:45 define la plantilla pfSense con 6 adaptadores (em0–em5), insuficiente para em6–em19; 00-Introduccion.md:83, 05-SLA:90 y 07-Resumen-Final.md:89 dicen 24 adaptadores; 01:139, 02:24, 07:14 y ESTADO-Y-REANUDACION.md:11 dicen «14 interfaces», pero el mapa wan→em2…opt14→em19 son 17 lógicas (conf2.php:67 cuenta «3 WAN + gestión + servicios + 12 clientes»). 03-Monitoreo-y-FCAPS.md:196 dice «11/11 interfaces». El volcado real enumera 17 lógicas.

9) Topología con switch vs real: guia-topologia-gns3.md:71-90 y D:/SierraNet-ISP/scripts/templates.py:47-53,73-79 siguen describiendo/construyendo SW-CORE y el troncal en el adapter 1; guia-switch.md:12-19,50-58 describe un equipo que 07-Resumen-Final.md:86-89 da por eliminado. Conteo de nodos también inconsistente: guia-topologia-gns3.md:57,94 dice 19, pero su tabla §4 (:61-69) enumera 20 (3 ISP + 1 NAT + 1 pfSense + 1 switch + 2 servidores + 10 residenciales + 2 negocios); bitacoras/eventos.md:19 dice 20 nodos/21 enlaces; ESTADO-Y-REANUDACION.md:10 dice 19.

10) guia-isps.md invierte las NIC: :8-12 y :20 ponen 100.64.x.1/30 en eth1 «hacia PFSENSE» y el DHCP del host en eth0; pero user-data-isp-a.yaml:24 (y b/c) asigna 100.64.10.1/30 a eth0 con MASQUERADE por eth1 (:26), coherente con templates.py:73-76 (ISP adapter 0→PFSENSE, adapter 1→NAT-OUT). La IP coincide; la interfaz documentada no.

11) IPs huérfanas del switch: 10.10.30.250/24 en configs/switch/setup-switch.sh:24 y configs/switch/setup-vlan-switch.sh:38; ipam.json:92 afirma que «solo aparece en configs/switch/setup-switch.sh», omitiendo setup-vlan-switch.sh:38. No está en la VM real.

12) Acceso al frontend Zabbix: ipam.json:22-23 reserva 28080; boot_noc.sh:31 y nms_nic.py:51 usan 127.0.0.1:28080; zabbix_provision.py:14 y :280 usan 18080 por defecto (inconsistente). El NAT interno 10.0.2.15 de eth1 de SRV-NMS solo consta en ipam.json:95 y no es direccionamiento del ISP.

13) Wi-Fi del host: ipam.json:7 reserva 10.102.56.0/22; 07-Resumen-Final.md:93 dice 10.102.58.0/22. Rangos distintos para el mismo hecho; ninguno aparece en la config de pfSense.

14) SRV-NMS: 03-Monitoreo-y-FCAPS.md:24 lo describe como appliance Rocky Linux 8.10; 05-SLA:102 dice Ubuntu 24.04. user-data-nms.yaml:36 fija 10.10.30.10/24 en ens3 y :84 publica la web Zabbix en 8081:8080, mientras 03-Monitoreo-y-FCAPS.md:30 dice nginx+PHP en puerto 80. La IP 10.10.30.10 coincide en todos.

15) Zabbix/NOC: 03-Monitoreo-y-FCAPS.md:32 declara 10 hosts, pero zabbix_provision.py:90-110 crea 9 (PFSENSE, SRV-NMS, SRV-SERVICIOS, ISP-A/B/C, C-R01..C-R03). configs/servidores/noc.py:22-31 replica la colisión (C-R01 em8 10.10.10.1, C-R09 em16 10.10.10.1, C-N01 em18 10.10.20.1) y lista 8 interfaces, no las 17.

16) Lo que SÍ coincide con el volcado: WANs 100.64.10/20/30.2 (conf2.php:39-41), gestión 10.10.30.1/em7 y servicios 10.10.40.1/em6 (conf2.php:50-58), clientes em8..em19 con descr C_R0x/C_N0x (conf2.php:19-30), y las 12 IP/MAC de reservas.csv:2-13 con 01:69-80 e ipam.json:70-81. Fuera de pfSense, ISP .1/30, SRV-NMS .30.10 y SRV-SERVICIOS .40.10 coinciden con cloud-init (user-data-isp-*.yaml, user-data-nms.yaml:36, user-data-servicios.yaml:39).

No se abrió ninguna imagen ni PDF; solo se citaron rutas de evidencia visual.

**Entradas:** 34

---

## Agente a8d950d4a03da7d1e

**Fuente:** Lectura directa, sin abrir ningun archivo de imagen, de D:/SierraNet-ISP/scripts/*.py, *.sh y *.ps1; D:/SierraNet-ISP/configs/servidores/*.py y *.yml; D:/SierraNet-ISP/configs/pfsense/*.php; D:/SierraNet-ISP/configs/cloudinit/*.yaml; D:/SierraNet-ISP/configs/ipam.json; D:/SierraNet-ISP/configs/clientes/reservas.csv; D:/SierraNet-ISP/configs/switch/*.sh; D:/SierraNet-ISP/gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3; el gns3_server.ini real en C:/Users/Asus/AppData/Roaming/GNS3/2.2/; y el volcado ipdump.php provisto en la tarea. Se ejecuto verify_ipam.py (16 OK, 0 avisos, 0 errores) y verify_ipam.py --live (16 OK, 1 aviso, 0 errores).

**Observaciones:**

PLAN vs REALIDAD: ipam.json describe 7 interfaces de pfSense (opt3=bridge0 con em8-em17, opt13=bridge1 con em18-em19), 4 pools DHCP y cero colisiones; el volcado real tiene 15 interfaces (14 de cliente), 14 pools DHCP, ningun bridge y 12 colisiones (10.10.10.1 en 10 interfaces, 10.10.20.1 en 2). verify_ipam.py valida exclusivamente el JSON, no el laboratorio. Los "16 OK / 0 avisos / 0 errores" son solo 5 categorias: 12 mensajes por dispositivo de rangos reservados + 1 duplicados + 1 solape + 1 gateways + 1 clientes.

HUECOS DEL PROPIO VERIFICADOR (verify_ipam.py):
- El chequeo de clientes es tautologico: main() pasa la MISMA lista `clientes` como `devices` y como `esperados` (lineas 250-252 y 159-178), asi que "12 clientes presentes" no puede fallar nunca; si un cliente falta, desaparece de ambas listas.
- `pools_dhcp` y `obsoleto` del JSON nunca se leen (main solo toma devices, reservados y clientes): no detecta pools duplicados, IP estatica dentro de un pool, ni que 10.10.30.250 siga en scripts.
- `check_dupes`, `check_reserved` y `check_overlap` no reciben la lista de clientes: IP de cliente duplicada, MAC duplicada o cliente en rango reservado pasan sin aviso.
- `check_overlap` descarta por diseno las subredes identicas ("convivencia normal"); ese es exactamente el fallo real (10 interfaces sin bridge con 10.10.10.0/24). Si el mapa describiera las 10 interfaces sueltas, el verificador daria OK igual.
- `check_gateway` solo ve 5 gateways y no comprueba que el gateway no sea IP de otro equipo, ni unicidad, ni alcanzabilidad.
- ipaddress(..., strict=False) normaliza 10.10.10.1/24 a 10.10.10.0/24: una direccion de red mal escrita pasa.
- "bridge0 (em8-em17)" es texto libre en `iface`: no valida pertenencia real al bridge ni que pfSense lo tenga configurado.
- La ruta --live depende de scripts/_pf_ipdump.ps1, que NO existe; siempre cae en "sin scripts/_pf_ipdump.ps1" (1 aviso) y devuelve 0 errores. Aunque existiera, solo contaria las COLISIONES que pfSense se autodeclara: nunca compara el mapa contra las IPs reales ni contra los pools.
- El mensaje de error sugiere `--init`, opcion que no existe en el parser.
- "Sin IPs duplicadas entre 12 interfaces" se refiere a las 12 entradas del mapa, no a las 25+ IPs reales de pfSense; el mapa omite em8..em19 como entidades separadas y toda la realidad de pools.

DIRECCIONES Y PLANES OBSOLETOS:
- 10.10.30.250/24 persiste en configs/switch/setup-switch.sh:24 y setup-vlan-switch.sh:38; el switch ya no existe en el proyecto GNS3 (20 nodos, sin SW-CORE) ni en el volcado.
- 10.10.50.1/24 y pool 10.10.50.100-200 solo en configs/pfsense/conf.php; VLAN 50 nunca implementada (ipam.json ya la marca obsoleta).
- templates.py y build_topology.py siguen armando SW-CORE de 16 puertos, PFSENSE con 6 adaptadores y enlaces al switch; el proyecto real tiene PFSENSE con 24 adaptadores, MGMT-HOST en vez de SW-CORE y 21 enlaces distintos. `build_topology.py --verify` fallaria y `--recreate` borraria el laboratorio actual para reconstruir el diseno viejo.
- boot_noc.sh:100 ejecuta scripts/start_clients.py, inexistente; el script real es clients.py.
- conf2.php:5 declara em5=MGMT(lab) sin IP; em5 no esta en el volcado ni cableado (adaptadores 0, 1, 5 y 20-23 de PFSENSE quedan sin enlace).
- conf.php usa opt5/opt6 como WAN2/WAN3 con GW_OPT5/GW_OPT6; conf2.php usa wan2/wan3 con GW_WAN2/GW_WAN3 y reutiliza opt5/opt6 como C-R03/C-R04. Dos esquemas de nombres contradictorios sobre las mismas claves.
- noc.py:19 fija PFSENSE=10.10.40.1 (interfaz SERVICIOS, no la gestion 10.10.30.1) y su lista INTERFACES (lineas 22-31) hace ping a 10.10.10.1 para C-R01 y C-R09: comprueba la IP de pfSense, no la de los clientes; solo lista 8 de las 15 interfaces y su mapa habla de VLAN 10/20/30/40, que ya no existen.
- NMS: build_zabbix_seed.sh:47 pone 10.10.30.10 (el propio NMS) como nameserver; user-data-nms.yaml usa 10.10.40.10 y 8.8.8.8. Dos valores distintos para el mismo rol.
- C-N01/C-N02 no tienen seed cloud-init adjunto (cdrom vacio en el .gns3) y clients.py afirma "DHCP real con reserva por MAC"; el volcado dice 0 reservas DHCP. El docstring no corresponde al estado real.
- SRV-SERVICIOS tiene 2 NICs: adapter 0 -> MGMT-HOST (cloud) y adapter 1 -> PFSENSE em6, pero cloud-init solo configura ens3=10.10.40.10 con gateway 10.10.40.1; si ens3 es la primera NIC, la IP de servicios quedaria en la NIC de gestion.
- ipam.json declara SRV-NMS y SRV-SERVICIOS en eth0; cloud-init y build_zabbix_seed usan ens3.

PUERTOS Y RANGOS QUE CHOCAN O ENGANAN:
- 18080 (zabbix_provision.py lineas 14 y 280) vs 28080 (nms_nic.py:50, boot_noc.sh:31, zabbix_capture.py:30). El 18080 se abandono por colision con los UDP 10042-10123 de VPCS (nms_nic.py:8-9); zabbix_provision.py apunta hoy a un puerto sin listener.
- VNC reales: 5900 PFSENSE, 5901-5903 ISP-A/B/C, 5905 SRV-SERVICIOS, 5906 SRV-NMS, 5907 C-N01, 5908 C-N02; ipam.json solo reserva 5900-5906 y deja 5907/5908 fuera de esa entrada (aunque 5000-10000 los cubre).
- Consolas telnet VPCS reales 5007-5030 (C-R09=5030, C-R10=5029); boot_noc.sh:99 afirma 5006-5025. GNS3 las asigna de forma no determinista y varias caen fuera del comentario.
- 8081 lo usan el NOC (noc.py en SRV-SERVICIOS) y el zabbix-web del diseno docker (8081:8080 en SRV-NMS); no coinciden en host, pero el compose y el NOC comparten numero. 8080 es WordPress en SRV-SERVICIOS y el puerto interno del zabbix-web docker (mapeado a 8081): el par 8080/8081 queda cruzado.
- ipam.json marca 10050-10051 como "dentro del rango UDP de GNS3"; son TCP y el rango de GNS3 es UDP, no hay colision real. El verificador no comprueba puertos en ningun caso.
- 5904 no esta asignado a ningun nodo (hueco entre 5903 y 5905).

MONITOREO CONTRADICTORIO:
- zabbix_provision.py crea el host PFSENSE con interfaz de AGENTE 10.10.30.1:10050 y de SNMP 10.10.30.1:161; pfSense no corre agente Zabbix, solo bsnmpd (pf_recover.sh). Ese item de agente queda en error.
- Solo se aprovisionan C-R01..C-R03 en Zabbix (bucle range(1,4)); C-R04..C-R10 y C-N01/C-N02 no estan en el NMS.
- El DNS de todos los pools DHCP es 10.10.40.10; SRV-NMS se configura a si mismo (10.10.30.10) como DNS en build_zabbix_seed.sh. BIND de servicios escucha en 10.10.40.10 y 127.0.0.1, responde a 10.10.0.0/16 y reenvia a 8.8.8.8/1.1.1.1.
- El pool DHCP .100-.200 de cada segmento contiene las IPs estaticas .101-.110 de los VPCS y .101/.102 de los Alpine; no hay exclusiones ni reservas en pfSense, asi que un lease puede entregar una IP ya usada estaticamente (hoy hay 10 pools 10.10.10.100-200 identicos en em8..em17).

RANGOS RESERVADOS DEL JSON SIN USO EN NINGUN SCRIPT: 10.102.56.0/22 (Wi-Fi del host), 192.168.56.0/24 (VirtualBox), 169.254.0.0/16, 127.0.0.0/8, 224.0.0.0/4, 240.0.0.0/4, 0.0.0.0/8. El unico uso real de 100.64.0.0/10 son las tres WAN y los tres ISP, como corresponde.

**Entradas:** 59

---

## Agente adc583eabff6cfcbe

**Fuente:** D:/SierraNet-ISP/00-Introduccion.md; D:/SierraNet-ISP/01-Topologia-y-Arquitectura.md; D:/SierraNet-ISP/02-Servicios-Implementados.md; D:/SierraNet-ISP/03-Monitoreo-y-FCAPS.md; D:/SierraNet-ISP/04-Politicas-de-Seguridad.md; D:/SierraNet-ISP/05-SLA-y-Mesa-de-Ayuda.md; D:/SierraNet-ISP/06-Registro-de-Incidencias.md; D:/SierraNet-ISP/07-Resumen-Final.md; D:/SierraNet-ISP/presentacion/presentacion.md. Lectura completa 2026-11-28; contraste con el volcado ipdump.php real de pfSense del contexto y con configs/ipam.json.

**Observaciones:**

1) VLAN 50 EXPANSION: 10.10.50.0/24 y gateway 10.10.50.1 estan en 00 §7, 01 §2.1, 04 §2 y presentacion §2; 01 le asigna DHCP .100-.200. No hay interfaz, IP ni pool en el volcado real de pfSense ni segmento en GNS3. 02 §10 y 07 §5 la citan como trabajo futuro (proxy/cache) y configs/ipam.json la marca obsoleta. Unico rastro de configuracion: conf.php (era del switch) opt2 em1.50 10.10.50.1/24. Contradiccion interna: 01 le da DHCP .100-.200, pero 02 §2.1 enumera 14 interfaces DHCP y no incluye VLAN 50.

2) 192.168.99.0/24: 01 §4 la asigna a em5 (MGMT del host) sin IP de pfSense; 05 §4.1 la asigna al nodo cloud MGMT-HOST; 04 §4 menciona 'MGMT del host'. El volcado real no tiene em5: conf2.php solo la nombra en el comentario de cabecera. Analisis previo: el host tiene 192.168.99.100/24 y ipam.json reserva la subred como VirtualBox Host-Only. La administracion termino por VNC/PHP-CLI (07 Reto 5), no por em5. No se documenta gateway para esta subred.

3) 802.1Q vs interfaces directas: 00 §4 afirma en una sola fila '5 VLAN 802.1Q sobre el troncal; 14 interfaces de acceso directo'; 01 §3.1 justifica el troncal y su nota de trazabilidad dice que el switch se elimino; 03 §7 y 07 §1.1 dicen 'VLAN 802.1Q verificado en kernel (em1.10, em1.30 activas)'. En el estado real no hay VLAN 802.1Q ni bridge: em8-em17 comparten 10.10.10.1/24 y em18-em19 comparten 10.10.20.1/24. em1 no existe en el mapa final (WAN1=em2), por lo que em1.10/em1.30 son referencias de la era del switch. Solo se citan 2 VLAN activas (10 y 30); nunca em1.20, em1.40 ni em1.50.

4) La colision esta documentada como diseno normal: 01 §2.1/§4 lista '10.10.10.1 (em8-em17)' y '10.10.20.1 (em18-em19)'. Eso coincide exactamente con lo que pfSense reporta hoy (10.10.10.1 en 10 interfaces, 10.10.20.1 en 2). La nota de 01 afirma que la variante directa 'preserva el direccionamiento', y ese direccionamiento es la causa de la colision. Ningun documento academico menciona el plan bridge0/bridge1 de configs/ipam.json; describen 10 interfaces separadas, no un puente.

5) DHCP y reservas: 02 §2.1 documenta .100-.200 replicado en opt3-opt12 (misma subred 10 veces), opt13-14, lan y opt1; coincide con el estado real (pools identicos). 01 §2.3 y 02 §2.1 afirman 'reservas estaticas de 12 clientes' con MAC; el volcado real no tiene ninguna reserva/staticmap. 06 Caso 02, 07 y presentacion ('DHCP 12 reservas OK') asumen DHCP, pero los clientes usan IP estatica .101-.110 y .101-.102. El rango .100-.200 solapa esas IP: sin reservas, el pool puede entregarlas. 01 asigna .100-.200 a VLAN 50; 02 no la incluye entre las 14 interfaces DHCP. SRV-NMS .10 y SRV-SERVICIOS .10 quedan fuera de los pools, sin colision con DHCP.

6) Contadores de interfaces incompatibles: 24 (00 diagrama, 01 §4, 03, 05, presentacion), 14 de acceso (00, 02, 03, 06, 07, presentacion), 8 'interfaces principales' (03 Vista 3), 11/11 en el dashboard (03 §5), 8/8 en Evidencias/reportes/VERIFICACION-FINAL.txt y 17 asignadas en el volcado real (3 WAN + lan + opt1 + 12 clientes). '24' parece el numero de adaptadores de la VM, no de interfaces configuradas; ningun documento lo aclara y em5 falta.

7) SRV-NMS/monitoreo: 03 §1.2 dice Zabbix 7.0.32 LTS sobre appliance Rocky Linux 8.10 en 10.10.30.10; 05 §4.2 dice SRV-NMS Ubuntu 24.04 con Zabbix, Grafana y ntopng; 03 §1.1 dice que se descarto Zabbix/Grafana por falta de Internet y se hizo NOC Python en 10.10.40.10:8081; 00 dice 'Zabbix 7 + Grafana + ntopng'; 07 §5 lista desplegar el NOC completo como trabajo futuro; presentacion lo presenta como solucion. No queda claro que corre en 10.10.30.10 y que en 10.10.40.10. 05 tampoco incluye el NOC Python entre los servicios de SRV-SERVICIOS.

8) Zabbix: 03 §1.2 declara '10 hosts (PFSENSE, 3 ISP, SRV-NMS, SRV-SERVICIOS, 3 clientes)' pero enumera 9 (1+3+1+1+3). Los 3 clientes contradicen la limitacion del mismo 03 §1.2: los VPCS no reciben trafico de retorno; C-R01 respondio una vez y dejo de hacerlo tras el reinicio. El estado real confirma que los 10 residenciales no responden a ICMP y su tabla ARP esta vacia.

9) 07 Reto 4 afirma 'los 10 clientes residenciales arrancan y responden (pfSense -> 10.10.10.101 = 2/2, 0 % perdida)'; 03 §1.2 dice lo contrario (sin retorno; C-R01 solo una vez). El estado real (solo C-R01 respondio una vez, ARP vacia, pfSense aprende MAC) respalda la limitacion de 03, no el resultado de 07 ni el OK de presentacion.

10) Casos FCAPS que dependen de trafico de cliente: 06 Caso 02 (DHCP desde C-R01), Caso 05 (iperf3 desde C-R01), Caso 10 (ssh desde C-R01), Caso 11 (integrador) y 04 §3.2 ('C-R01 -> ssh 10.10.30.1 RECHAZADO') presuponen cliente->red. Con los VPCS sin retorno, esas pruebas no son reproducibles en el estado actual. Ademas 03 §4.5 cita 'Blocked: 0' como evidencia de seguridad, mientras 04/06 afirman un bloqueo SSH registrado; con Blocked=0 no se contabilizo ningun bloqueo.

11) ntopng: 03 §4.3 dice que ntopng no es instalable sin Internet y que los datos salen de contadores de pfSense; 06 Casos 05, 06 y 11 y presentacion usan ntopng como evidencia ('top talker', migracion de trafico, dashboard); 05 lo lista como servicio de SRV-NMS. Contradiccion sobre su existencia.

12) Internet/8.8.8.8: 02 §5.3, 03 §5.1 y 07 verifican ping a 8.8.8.8 y NAT; 03 §1.1/§7 y 07 Reto 5 dicen que las VMs no tienen salida a Internet porque el nodo cloud no puentea. 02 §3 configura forwarders 8.8.8.8/1.1.1.1 que, bajo esa limitacion, no tendrian salida. No se aclara si 8.8.8.8 responde realmente o es una prueba puntual.

13) Servicios instalados sin Internet: 02 documenta BIND9, WordPress/Docker (:8080, prueba 200/302), iperf3 y Postfix en 10.10.40.10; 03 §1.1 dice que no se pueden descargar imagenes Docker ni instalar paquetes; 07 Reto 7 confirma que los paquetes no se instalaban sin Internet. No se explica el origen de las imagenes/paquetes.

14) ACL: 02 §8 limita SNMP a 10.10.30.0/24 pero los snmpwalk apuntan a 10.10.40.1 y 10.10.40.10 (VLAN 40), fuera de la ACL. 02 §3.1 allow-query 10.10.0.0/16 cubre todo 10.10.x, incluidas subredes no implementadas, y es mas amplio que las 4 subredes reales.

15) Wi-Fi del campus: 07 Reto 5 cita 10.102.58.0/22; el analisis previo del host da 10.102.56.118/22 e ipam.json reserva 10.102.56.0/22. El prefijo .58 no aparece en la configuracion del host ni en ipam.json.

16) IPs de la era switch que ya no se usan: 10.10.30.254/24 (gestion provisional en docs/guia-pfsense.md) y 10.10.30.250/24 (switch SW-CORE en configs/switch/setup-switch.sh y setup-vlan-switch.sh). Ninguna existe en el volcado real. 10.10.50.1/24 solo sobrevive en conf.php (opt2 em1.50). 192.168.99.0/24 no tiene IP de pfSense. em1.10/em1.30 no existen en el mapa final.

17) Rangos reservados: los tres /30 WAN estan en 100.64.0.0/10 (CGNAT, RFC 6598), no en RFC1918; ipam.json lo reserva y prohibe usarlo en LAN. Los documentos no lo etiquetan como CGNAT. 8.8.8.8/1.1.1.1 son externos y 10.102.56.0/22 es el Wi-Fi real del host; 192.168.99.0/24 es host-only/VirtualBox. No hay IP documentada dentro de 10.0.2.0/24, 169.254/16 ni multicast; 127/8 solo aparece como 127.0.0.1 del NOC.

18) Verificacion IPAM: configs/ipam.json valida 16 OK contra un plan (bridge0/bridge1) que pfSense no tiene; verify_ipam.py --live depende de scripts/_pf_ipdump.ps1, que no existe, y check_expected_clients compara los clientes contra si mismos (analisis previo). El '16 OK' no certifica el laboratorio real ni la ausencia de colisiones.

19) Otras discrepancias numericas: 06 Caso 01 detalla parada de ISP-A en 6.3 s y '<6 s', mientras 03 §4.4 y presentacion citan '<5 s'; 03 §1.2 mide ISP-A en 14.5 ms y 03 §4.4/07 en 0.78-1.31 ms. No afectan el direccionamiento pero son cifras incompatibles.

20) Nombres de interfaz/pf: 03 §1.2 dice que el guion bajo tampoco sirve y la solucion es WAN1ISPA sin separadores; 07 Reto 4b dice que la solucion fueron guiones bajos en C_R01_CASA_RUIZ. Son ambitos distintos (WAN vs descr de cliente), pero la regla general queda contradictoria. El volcado real si muestra descripciones con guion bajo en opt3-opt14.

21) Diagramas de VLAN: 00 §7 dibuja la rama VLAN 50; 01 y presentacion solo dibujan VLAN 10-40 (presentacion ademas lista VLAN 50 en su tabla); 04 lista las 5 en tabla. La representacion grafica no coincide entre documentos.

**Entradas:** 45

---

## Agente a871e366f0877906a

**Fuente:** D:/SierraNet-ISP/configs/pfsense/*.php (conf.php, conf2.php, pfrule.php, ipdump.php, apply.php, ff.php, filter_sync.php, filtersync.php, conf-zabbix.php, ipmap.php) + D:/SierraNet-ISP/configs/cloudinit/*.yaml, contrastado con el volcado real de pfSense (ipdump.php) y D:/SierraNet-ISP/gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3

**Observaciones:**

FUENTES: D:/SierraNet-ISP/configs/pfsense/{conf.php, conf2.php, pfrule.php, ipdump.php, apply.php, ff.php, filter_sync.php, filtersync.php, conf-zabbix.php, ipmap.php} y D:/SierraNet-ISP/configs/cloudinit/*.yaml; contraste con el volcado real de pfSense y con D:/SierraNet-ISP/gns3/projects/92661fd2-83c8-470e-beaf-480a60bf631b/SierraNet-ISP.gns3 (20 nodos, 21 enlaces).

pfrule.php, apply.php, ff.php, filter_sync.php y filtersync.php NO declaran ninguna IP (solo recargan interfaces/filtro). ipdump.php tampoco declara IPs: es el volcado.

(a) SUBREDES DECLARADAS QUE YA NO EXISTEN EN LA TOPOLOGIA ACTUAL
1. 10.10.50.0/24 (VLAN 50 EXPANSION, gw 10.10.50.1, pool .100-.200): conf.php:45 y conf.php:128; tambien 01-Topologia-y-Arquitectura.md:55, 04-Politicas-de-Seguridad.md:22, 00-Introduccion.md:90 y docs/guia-pfsense.md:64. No existe en conf2.php ni en el volcado real (no hay opt2). ipam.json:93-94 la marca obsoleta.
2. VLANs 802.1Q sobre em1: conf.php:16-37 y 41-45 crean VLAN 10/20/30/40/50 (em1.10..em1.50). conf2.php:34 borra $config['vlans'] y el volcado real no tiene ninguna VLAN. El adapter1 (em1) de PFSENSE no tiene enlace en el .gns3 (solo se usan adapters 2,3,4,6,7,8-19), asi que el "troncal hacia SW-CORE" nunca existio fisicamente. 07-Resumen-Final.md:13 y 01-Topologia-y-Arquitectura.md:140 siguen afirmando em1.10/em1.30 activas.
3. 192.168.99.0/24 / em5 MGMT: 01-Topologia-y-Arquitectura.md:128 y 05-SLA-y-Mesa-de-Ayuda.md:95. conf2.php:5 solo lo menciona en un comentario ("em5=MGMT(lab)") y nunca lo configura; em5 (adapter5) no tiene enlace y el volcado real no lo lista. MGMT-HOST tiene Ethernet 2 (puerto 0, 192.168.99.x) y Wi-Fi (puerto 1); solo el puerto 1 esta enlazado, y a SRV-SERVICIOS adapter0, no a pfSense.
4. 10.10.30.250/24 (gestion del switch): configs/switch/setup-switch.sh:24 y setup-vlan-switch.sh:38. El nodo SW-CORE ya no existe en el proyecto GNS3 y user-data-switch.yaml no asigna IP.
5. 10.10.30.254/24: docs/guia-pfsense.md:34-37 y :44 ("gestion provisional"). No esta en ningun PHP ni en el volcado real, donde el management es 10.10.30.1.

(b) IPS ASIGNADAS A DOS O MAS INTERFACES DISTINTAS
1. 10.10.10.1/24 en opt3..opt12 (em8..em17): conf2.php:19-28. Colision confirmada por el propio pfSense (10 interfaces). ipmap.php:5-9 documenta el mecanismo (el kernel responde ARP por una sola) y coincide con el sintoma: ARP vacia en los clientes. Es la misma IP en 10 dominios distintos.
2. 10.10.20.1/24 en opt13 y opt14 (em18/em19): conf2.php:29-30 (colision en 2).
3. Misma clave logica con IP distinta entre versiones: opt5/opt6 = WAN2/WAN3 con 100.64.20.2/100.64.30.2 en conf.php:61-62, pero opt5/opt6 = C-R03/C-R04 con 10.10.10.1 en conf2.php:21-22. Los gateways siguen el mismo patron: conf.php:67-75 genera GW_WAN/GW_OPT5/GW_OPT6; conf2.php:71-76 usa GW_WAN/GW_WAN2/GW_WAN3.
4. Tambien cambia la NIC de una misma IP: lan 10.10.30.1 pasa de em1.30 (conf.php:43) a em7 (conf2.php:50-53); opt1 10.10.40.1 pasa de em1.40 (conf.php:44) a em6 (conf2.php:55-58).
5. Dos management documentados para pfSense: 10.10.30.254 (docs/guia-pfsense.md:37) y 10.10.30.1 (conf2.php:52 y volcado real).
Nota: 100.64.10.1/20.1/30.1 aparecen dos veces porque son a la vez extremo del ISP (user-data-isp-*.yaml:24) y gateway de pfSense (conf2.php:71); es el mismo extremo del /30, no un duplicado de host.

(c) POOLS DHCP QUE SE SOLAPAN
1. 10.10.10.100-10.10.10.200 servido por 10 scopes identicos en opt3..opt12: conf2.php:91-99 ($dhcp_ifaces mapea opt3..opt12 a '10.10.10'); el volcado real lo confirma (em8..em17 todos 10.10.10.100-200).
2. 10.10.20.100-10.10.20.200 en opt13 y opt14: conf2.php:91-94.
3. conf.php no solapa subredes (un pool por VLAN), pero sus reservas .101-.110 y .101-.102 caen dentro del rango dinamico .100-.200 del mismo opt3/opt4 (conf.php:105-128).
4. El plan de ipam.json deja solo 4 scopes (opt3/bridge0, opt13/bridge1, lan, opt1; ipam.json:84-89) y por eso no solapa; pero esos bridges no existen hoy en pfSense (ipam.json:47-52).

(d) DOCUMENTADO PERO NO CONFIGURADO / CONFIGURADO PERO NO DOCUMENTADO
1. Las 12 reservas estaticas estan en 01-Topologia-y-Arquitectura.md:69-80, 02-Servicios-Implementados.md:24-31, docs/guia-pfsense.md:99-110 y configs/clientes/reservas.csv, pero solo las define conf.php:103-119. conf2.php:90-100 vacia $config['dhcpd'] y crea solo ranges, sin staticmap; el volcado real dice RESERVAS_DHCP: ninguna.
2. "14 interfaces": 06-Registro-de-Incidencias.md:131, 02-Servicios-Implementados.md:24 y Evidencias/reportes/VERIFICACION-FINAL.txt:6 hablan de 14 interfaces activas, pero el volcado real lista 17 (wan,wan2,wan3,lan,opt1,opt3..opt14). 14 es el numero de scopes DHCP (conf2.php:91-94, log conf2.php:101), no de interfaces.
3. Mapa de NICs: docs/guia-pfsense.md:34-37 dice WAN=em0, WAN2=em1, WAN3=em2, LAN=em3; la realidad es em2/em3/em4 y LAN=em7 (conf2.php:39-53 y enlaces del .gns3).
4. docs/guia-isps.md:8-12 y :23-24 dicen eth0->NAT-OUT y eth1->PFSENSE, con 100.64.x.1 en eth1 y MASQUERADE eth1->eth0; user-data-isp-a/b/c.yaml:24 asigna 100.64.x.1 a eth0 y hace MASQUERADE -o eth1 (:26), y el .gns3 enlaza ISP adapter0->PFSENSE y adapter1->NAT-OUT. La guia tiene eth0/eth1 invertidos.
5. DNS del NMS: user-data-nms.yaml:40 usa nameservers [10.10.40.10, 8.8.8.8]; build_zabbix_seed.sh:47 usa [10.10.30.10] (el mismo). Ademas el SRV-NMS desplegado ya no es la Ubuntu del cloud-init: el nodo GNS3 usa zabbix_appliance-7.0.32.qcow2.
6. SRV-SERVICIOS: el .gns3 lo enlaza por adapter0 a MGMT-HOST (puerto Wi-Fi) y por adapter1 a PFSENSE em6; user-data-servicios.yaml:39 pone 10.10.40.10/24 en ens3 sin precisar que NIC es. Si ens3=adapter0, la IP de servicios quedaria en el enlace al host y no en em6 (ESTADO-Y-REANUDACION.md:13 dice que la IP se fijo a mano por consola).
7. NOC: configs/servidores/noc.py:19 y diag.py:9 usan PFSENSE="10.10.40.1" (interfaz de servicios), mientras zabbix_provision.py:97-99 y toda la documentacion usan 10.10.30.1.
8. BIND: user-data-servicios.yaml:44,49-51 usa 127.0.0.1, 8.8.8.8 y 1.1.1.1, listen-on 10.10.40.10 y allow-query 10.10.0.0/16; solo hay zona inversa para 10.10.40.0/24 (:58), ninguna para 10.10.10/20/30.
9. El verificador no mide la realidad: verify_ipam.py valida solo ipam.json (12 entradas) y su modo --live depende de scripts/_pf_ipdump.ps1, que no existe (verify_ipam.py:183-186); de ahi 16 OK / 0 avisos / 0 errores pese a las 10 colisiones y 14 scopes reales. ipam.json:47-52 declara bridge0/bridge1 como si existieran.
10. Artefactos stale: scripts/templates.py:19-22 define la plantilla pfSense con adapters=6 y :47-53 incluye SW-CORE; el nodo real tiene 24 adapters y no hay SW-CORE.
11. ipdump.php:26 lee $if['dhcpd'] (campo de interfaz) en vez de $config['dhcpd']; la columna DHCP del volcado siempre sale "no" aunque existan scopes.

OTROS: 10.10.40.10 es a la vez SRV-SERVICIOS, DNS de los 14 pools (conf2.php:98) y nameserver del NMS (user-data-nms.yaml:40); 10.10.30.10 es SRV-NMS y nameserver en build_zabbix_seed.sh:47. En conf2.php los pools no definen gateway explicito: el gateway que reciben los clientes es la IP de cada interfaz (10.10.10.1 / 10.10.20.1 / 10.10.30.1 / 10.10.40.1).

**Entradas:** 60
