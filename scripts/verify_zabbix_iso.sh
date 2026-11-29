#!/bin/bash
# Simula la instalación offline usando SOLO el repositorio del ISO (file://), sin Internet.
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive
C=/root/zbx-iso/chroot
PKGS="zabbix-server-mysql zabbix-frontend-php zabbix-nginx-conf zabbix-sql-scripts zabbix-agent2 zabbix-get mariadb-server nginx php8.3-fpm php8.3-mysql php8.3-mbstring php8.3-bcmath php8.3-xml php8.3-gd php8.3-ldap php8.3-curl fping snmp snmpd"

cp -a "$C/etc/apt/sources.list" /root/sources.list.orig
mkdir -p "$C/etc/apt/sources.list.d"
rm -f "$C"/etc/apt/sources.list.d/*.list "$C"/etc/apt/sources.list.d/*.sources 2>/dev/null
cat > "$C/etc/apt/sources.list" <<'SRC'
deb [trusted=yes] file:/root/zbx-iso/repo ./
SRC

echo "== apt update (solo ISO) =="
chroot "$C" apt-get update -qq 2>&1 | tail -3

echo "== apt-get -s install =="
chroot "$C" apt-get -s install --no-install-recommends $PKGS > /root/sim.log 2>&1
echo "sim_rc=$?"
grep -cE "^Inst " /root/sim.log | sed 's/^/paquetes_a_instalar=/'
grep -E "^E:|not going to be installed|Unable to locate" /root/sim.log | head -5

echo "== apt-get install REAL (chroot) =="
chroot "$C" apt-get install -y -qq --no-install-recommends $PKGS > /root/real-install.log 2>&1
echo "install_rc=$?"
tail -5 /root/real-install.log

echo "== artefactos =="
chroot "$C" bash -lc '
  /usr/sbin/zabbix_server -V 2>/dev/null | head -2
  /usr/sbin/zabbix_agent2 -V 2>/dev/null | head -2
  nginx -v 2>&1
  php -v 2>/dev/null | head -1
  mariadbd --version 2>/dev/null
  ls -la /usr/share/zabbix-sql-scripts/mysql/server.sql.gz
  ls -la /usr/share/zabbix/index.php
  ls -la /etc/zabbix/nginx.conf /etc/zabbix/php-fpm.conf /etc/zabbix/zabbix_server.conf
' 2>&1

cp -a /root/sources.list.orig "$C/etc/apt/sources.list"
