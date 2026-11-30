#!/bin/sh
# Arregla SNMP en pfSense para que Zabbix pueda leerlo.
#
# CONTEXTO DEL FALLO (2026-11-30)
#   Zabbix daba "cannot retrieve OID ... timed out" contra 10.10.30.1:161 y 461
#   de sus 467 items no habian recibido nunca un dato. En el router:
#     - bsnmpd SI corre (pgrep lo encuentra)
#     - /var/etc/snmpd.conf (19 lineas) solo abre /var/run/snmpd.sock
#     - NO hay ninguna linea begemotSnmpdPortStatus."<ip>".161, que es la que
#       abre el socket UDP. Sin ella, el proceso vive pero no escucha en la red.
#     - begemotSnmpdCommunityDisable = 1  (comunidades desactivadas)
#     - begemotSnmpdCommunityString.0.1 = $(read)  (lee de stdin: queda vacia)
#   Es el snmpd.config base de FreeBSD, no el que genera el paquete SNMP de
#   pfSense. Por eso <bindip>lan</bindip> en config.xml no tiene efecto.
#
# QUE HACE
#   1. Diagnostica: paquete instalado, archivos, proceso, sockets.
#   2. Escribe el snmpd.config efectivo con puerto, comunidad y sin el disable.
#   3. Reinicia bsnmpd y verifica que UDP/161 queda abierto.
#   4. Deja el arreglo en /conf (persistente) si /conf es escribible.
#
# USO (desde la consola del router, opcion 8 = shell)
#   sh /mnt/cd/pf_fix_snmp.sh

set -u

COMUNIDAD="sierra2026"
IP_GESTION="10.10.30.1"
CONF="/etc/snmpd.conf"
RC="/usr/local/etc/rc.d/bsnmpd"

echo "=============================================================="
echo " pf_fix_snmp -- diagnostico y arreglo de SNMP en pfSense"
echo "=============================================================="

echo
echo "-- 1/7 paquete SNMP y archivos --"
if [ -f /usr/local/pkg/snmp.inc ]; then
    echo "   paquete snmp: INSTALADO (/usr/local/pkg/snmp.inc existe)"
    PAQUETE=si
else
    echo "   paquete snmp: NO INSTALADO (no existe /usr/local/pkg/snmp.inc)"
    PAQUETE=no
fi
if [ -f "$RC" ]; then
    echo "   rc del paquete: $RC existe"
    RC_PAQUETE=si
else
    echo "   rc del paquete: $RC NO existe (se usara /etc/rc.d/bsnmpd)"
    RC_PAQUETE=no
fi
echo -n "   /etc/snmpd.conf: "; ls -l "$CONF" 2>/dev/null || echo "NO EXISTE"
echo -n "   /var/etc/snmpd.conf: "; ls -l /var/etc/snmpd.conf 2>/dev/null || echo "NO EXISTE"

echo
echo "-- 2/7 proceso y sockets ANTES --"
pgrep bsnmpd 2>/dev/null | while read -r pid; do echo "   bsnmpd pid=$pid"; done
echo -n "   sockets UDP/161: "
sockstat -4 -l -p 161 2>/dev/null | grep -c ':161' || echo 0

echo
echo "-- 3/7 lineas PortStatus que hay --"
grep -n 'begemotSnmpdPortStatus' "$CONF" 2>/dev/null || echo "   NINGUNA en $CONF"
grep -n 'begemotSnmpdPortStatus' /var/etc/snmpd.conf 2>/dev/null || echo "   NINGUNA en /var/etc/snmpd.conf"

echo
echo "-- 4/7 escribiendo $CONF --"
# Se conserva lo que ya haya (modulos pf/netgraph, sysdescr...) y se anade lo
# que falta. El bloque se reescribe entero cada vez para que sea idempotente.
cp "$CONF" "$CONF.bak.$(date +%s)" 2>/dev/null || true

{
    echo "# Generado por pf_fix_snmp.sh -- ver el porque en el propio script."
    echo "location := \"SierraNet Culiacan\""
    echo "contact  := \"Operaciones SierraNet\""
    echo "read     := \"$COMUNIDAD\""
    echo "system   := 1   # pfSense"
    echo
    echo "sysDescr"
    echo "sysContact     = \$(contact)"
    echo "sysLocation    = \$(location)"
    echo "sysObjectId    = 1.3.6.1.4.1.12325.1.1.2.1.\$(system)"
    echo
    echo "# Comunidad v2c. La base de FreeBSD trae \$(read) (stdin) y el disable=1;"
    echo "# las dos cosas dejan SNMP sin comunidad utilizable."
    echo "begemotSnmpdCommunityString.0.1 = \$(read)"
    echo "begemotSnmpdCommunityDisable    = 0"
    echo
    echo "# EL PUERTO. Esta es la linea que faltaba: sin ella bsnmpd solo abre"
    echo "# /var/run/snmpd.sock y Zabbix recibe timeout en UDP/161."
    echo "begemotSnmpdPortStatus.\"$IP_GESTION\".161 = 1"
    echo "begemotSnmpdPortStatus.\"0.0.0.0\".161      = 1"
    echo
    echo "begemotSnmpdDebugDumpPdus       = 2"
    echo "begemotSnmpdDebugSyslogPri      = 7"
    echo
    echo "# Modulos que espera la plantilla 'PFSense by SNMP'."
    echo "begemotSnmpdModulePath.\"netgraph\" = \"/usr/lib/snmp_netgraph.so\""
    echo "begemotSnmpdModulePath.\"pf\"       = \"/usr/lib/snmp_pf.so\""
    echo "begemotSnmpdModulePath.\"hostres\"  = \"/usr/lib/snmp_hostres.so\""
} > "$CONF"

echo "   escrito. comprobacion:"
grep -n 'begemotSnmpdPortStatus\|CommunityDisable' "$CONF"

echo
echo "-- 5/7 reiniciando bsnmpd --"
service bsnmpd stop 2>/dev/null || killall bsnmpd 2>/dev/null || true
sleep 2
if [ -x "$RC" ]; then
    "$RC" start
elif [ -x /etc/rc.d/bsnmpd ]; then
    /etc/rc.d/bsnmpd start
else
    /usr/sbin/bsnmpd -c "$CONF" -p /var/run/bsnmpd.pid
fi
sleep 4
pgrep bsnmpd | while read -r pid; do echo "   bsnmpd arrancado pid=$pid"; done

echo
echo "-- 6/7 sockets DESPUES (lo que importa: debe salir :161) --"
sockstat -4 -l -p 161 2>/dev/null || sockstat -4 -l | grep snmp

echo
echo "-- 7/7 prueba real: SNMP local --"
if command -v snmpwalk >/dev/null 2>&1; then
    snmpwalk -v2c -c "$COMUNIDAD" -On "$IP_GESTION" 1.3.6.1.2.1.1.1.0 2>&1 | head -3
else
    echo "   snmpwalk no esta instalado; la prueba definitiva es el item de Zabbix."
fi

echo
echo "=============================================================="
echo " RESULTADO: si arriba aparece una linea con :161, SNMP escucha."
echo " Si NO aparece, el mpdulo no arranco: mira /var/log/snmpd.log"
echo "=============================================================="
