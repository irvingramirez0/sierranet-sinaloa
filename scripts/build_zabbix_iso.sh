#!/bin/bash
# Construye un ISO offline con Zabbix 7.0 LTS + MariaDB + nginx + PHP 8.3 para Ubuntu 24.04 noble.
# Se ejecuta DENTRO de WSL2 (Ubuntu 26.04, con Internet). No se ejecuta en el laboratorio.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

BASE=/root/zbx-iso
ROOT=$BASE/chroot
REPO=$BASE/repo
OUT=$BASE/zabbix-7.0-offline-amd64.iso

rm -rf "$BASE"
mkdir -p "$ROOT" "$REPO/pool"

echo "== [1/7] debootstrap noble minbase =="
debootstrap --variant=minbase --arch=amd64 noble "$ROOT" http://archive.ubuntu.com/ubuntu/ \
  > "$BASE/debootstrap.log" 2>&1
cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
echo "   chroot: $(du -sh "$ROOT" | cut -f1)"

echo "== [2/7] herramientas dentro del chroot =="
chroot "$ROOT" bash -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl >/dev/null'

echo "== [3/7] repo Zabbix 7.0 noble =="
curl -fsSL -o "$ROOT/tmp/zabbix-release.deb" \
  https://repo.zabbix.com/zabbix/7.0/ubuntu/pool/main/z/zabbix-release/zabbix-release_7.0-2+ubuntu24.04_all.deb
chroot "$ROOT" dpkg -i /tmp/zabbix-release.deb >/dev/null
chroot "$ROOT" apt-get update -qq

echo "== [4/7] descarga del arbol de dependencias =="
chroot "$ROOT" apt-get -y -qq --download-only --no-install-recommends install \
  zabbix-server-mysql zabbix-frontend-php zabbix-nginx-conf zabbix-sql-scripts \
  zabbix-agent2 zabbix-get \
  mariadb-server nginx \
  php8.3-fpm php8.3-mysql php8.3-mbstring php8.3-bcmath php8.3-xml php8.3-gd php8.3-ldap php8.3-curl \
  fping snmp snmpd > "$BASE/apt-download.log" 2>&1

echo "== [5/7] copiar .deb al pool =="
cp -v "$ROOT"/var/cache/apt/archives/*.deb "$REPO/pool/" > "$BASE/copy.log"
COUNT=$(ls -1 "$REPO"/pool/*.deb | wc -l)
POOLMB=$(du -sm "$REPO/pool" | cut -f1)
echo "   paquetes: $COUNT   pool: ${POOLMB} MB"

echo "== [6/7] indice y contenidos =="
cd "$REPO"
dpkg-scanpackages --multiversion pool /dev/null 2>/dev/null | gzip -9 > Packages.gz
for p in zabbix-server-mysql zabbix-frontend-php zabbix-nginx-conf zabbix-sql-scripts zabbix-agent2; do
  f=$(ls pool/${p}_*_*.deb 2>/dev/null | head -1)
  [ -n "$f" ] && { echo "--- $p ($f)"; dpkg-deb -c "$f" | awk '{print $6}'; }
done > "$BASE/contents.txt"
grep -E "zabbix-sql-scripts|zabbix-nginx|nginx.d|server.sql.gz" "$BASE/contents.txt" | head -20

echo "== [7/7] ISO =="
genisoimage -quiet -rock -joliet -volid ZABBIX70OFF -o "$OUT" "$REPO"
ls -lh "$OUT"
sha256sum "$OUT" > "$OUT.sha256"
cat "$OUT.sha256"
