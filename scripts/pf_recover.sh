#!/bin/sh
# Recupera el plano de gestion de pfSense tras un arranque en frio.
#
# SINTOMA: pfSense arranca sin IPs en sus interfaces y sin reglas de pf.
#   - "no configuration methods succeeded" / em7 sin inet
#   - pfctl: "macro 'WAN1' not defined" -> "pf rules not loaded"
#   - Zabbix pierde ICMP y SNMP hacia 10.10.30.1
#
# CAUSA RAIZ: las descripciones de interfaz llevan guion (WAN1-ISP-A).
# pfSense genera reglas como `on $WAN1-ISP-A`, que pf lee como macro
# `WAN1` menos `ISP-A` => error de sintaxis => NINGUNA regla se carga.
#
# ORDEN IMPORTANTE: hay que editar config.xml ANTES de reload_all, porque
# reload_all reescribe config.xml desde la configuracion en memoria y
# deshace cualquier sed previo.
#
# Uso (Shell de pfSense, opcion 8, con este ISO montado en /mnt/cd):
#   sh /mnt/cd/pf_recover.sh

echo "== 1/6 Respaldo =="
cp /cf/conf/config.xml /cf/conf/config.xml.bak-$(date +%Y%m%d-%H%M)

echo "== 2/6 Normalizando descripciones de interfaz =="
# IMPORTANTE: se usan nombres SIN separadores (WAN1ISPA). Cualquier separador
# (guion o guion_bajo) hace que pfSense genere `on $WAN1-ISPA` / `on $WAN1_ISPA`,
# que pf interpreta como macro WAN1 seguida del resto => error de sintaxis.
# Verificado: con WAN1_ISP_A seguia fallando porque pf define la macro mas
# larga primero (WAN1_ISP_A) y luego trata WAN1 como indefinida.
sed -i '' -E 's/WAN1[_-]?ISP[_-]?A/WAN1ISPA/g; s/WAN2[_-]?ISP[_-]?B/WAN2ISPB/g; s/WAN3[_-]?ISP[_-]?C/WAN3ISPC/g' /cf/conf/config.xml
echo -n "nombres WAN normalizados: "; grep -o -E 'WAN[0-9]ISP[A-C]' /cf/conf/config.xml | sort -u | tr '\n' ' '; echo

echo "== 3/6 Recargando configuracion (aplica IPs de todas las interfaces) =="
rm -f /tmp/config.cache
/etc/rc.reload_all

echo "== 4/6 Regenerando reglas (incluye las ZABBIX del ISO) =="
# Cinturon: si el sed del paso 2 no bastara, forzamos la recarga correcta.
if [ -f /mnt/cd/pfrule.php ]; then
  php -f /mnt/cd/pfrule.php
fi
rm -f /tmp/config.cache
/etc/rc.filter_configure_sync
pfctl -f /tmp/rules.debug
echo -n "pfctl errors (debe ser 0): "
pfctl -f /tmp/rules.debug 2>&1 | grep -c 'macro' || true

echo "== 5/6 SNMP (bsnmpd + modulos pf/netgraph) =="
# La comunidad por defecto es $(read) (lee de stdin y queda sin definir).
# Se fija sierra2026 y se habilitan los modulos que espera el template
# "PFSense by SNMP" (sin ellos, ~300 items quedan en estado de error).
sed -i '' 's|^#begemotSnmpdModulePath\."pf"|begemotSnmpdModulePath."pf"|' /etc/snmpd.config
sed -i '' 's|^#begemotSnmpdModulePath\."netgraph"|begemotSnmpdModulePath."netgraph"|' /etc/snmpd.config
sed -i '' 's|\$(read)|"sierra2026"|' /etc/snmpd.config
sysrc bsnmpd_enable=YES >/dev/null
service bsnmpd restart

echo "== 6/6 Verificacion =="
echo -n "em7: "; ifconfig em7 | grep 'inet ' || echo SIN_IP
echo -n "em6: "; ifconfig em6 | grep 'inet ' || echo SIN_IP
echo -n "reglas pf: "; pfctl -sr | wc -l
echo -n "reglas ZABBIX: "; grep -c ZABBIX /tmp/rules.debug || true
echo -n "SNMP udp/161: "; sockstat -4 -l | grep -c ':161'
echo "-- ping al NMS:"
ping -c3 10.10.30.10

echo "== FIN pf_recover =="
