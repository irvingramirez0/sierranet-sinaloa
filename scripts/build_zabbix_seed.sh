#!/bin/bash
# Construye el ISO UNICO de SRV-NMS: seed cloud-init (etiqueta cidata) + repositorio APT offline.
# Uso en WSL2:  bash /mnt/d/SierraNet-ISP/scripts/build_zabbix_seed.sh
set -euo pipefail

SRC=/root/zbx-iso/repo          # pool/ + Packages.gz ya construidos
S=/root/seed-nmszbx
OUT=/root/zabbix-nms-seed.iso

rm -rf "$S"
mkdir -p "$S/pool"
cp -a "$SRC/pool/." "$S/pool/"
cp "$SRC/Packages.gz" "$S/Packages.gz"

cat > "$S/meta-data" <<'EOF'
instance-id: sierranet-nms-zbx-001
local-hostname: srv-nms
EOF

cat > "$S/user-data" <<'EOF'
#cloud-config
hostname: srv-nms
manage_etc_hosts: true
chpasswd:
  expire: false
  users:
    - {name: sierra, password: sierra2026, type: text}
    - {name: root,   password: sierra2026, type: text}
ssh_pwauth: true
users:
  - name: sierra
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
write_files:
  - path: /etc/netplan/50-sierranet.yaml
    permissions: "0600"
    content: |
      network:
        version: 2
        ethernets:
          ens3:
            addresses: [10.10.30.10/24]
            routes:
              - to: default
                via: 10.10.30.1
            nameservers:
              addresses: [10.10.30.10]
  - path: /usr/local/sbin/zbx-install.sh
    permissions: "0755"
    content: |
      #!/bin/bash
      set -euxo pipefail
      mkdir -p /media/cdrom
      mount -t iso9660 -o ro /dev/sr0 /media/cdrom || mount -t iso9660 -o ro /dev/sdb /media/cdrom
      mkdir -p /opt/zabbix-offline
      cp -a /media/cdrom/pool /opt/zabbix-offline/pool
      cp /media/cdrom/Packages.gz /opt/zabbix-offline/
      cat > /etc/apt/sources.list <<SRC
      deb [trusted=yes] file:/opt/zabbix-offline ./
      SRC
      apt-get update
      DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        zabbix-server-mysql zabbix-frontend-php zabbix-nginx-conf zabbix-sql-scripts \
        zabbix-agent2 zabbix-get mariadb-server nginx php8.3-fpm php8.3-mysql \
        php8.3-mbstring php8.3-bcmath php8.3-xml php8.3-gd php8.3-ldap php8.3-curl \
        fping snmp snmpd
      touch /var/lib/zbx-installed
runcmd:
  - netplan apply || true
  - /usr/local/sbin/zbx-install.sh > /var/log/zbx-install.log 2>&1 || true
  - systemctl enable --now mariadb nginx php8.3-fpm snmpd || true
final_message: "SRV-NMS: paquetes Zabbix instalados (log en /var/log/zbx-install.log)"
EOF

genisoimage -quiet -rock -joliet -volid cidata -o "$OUT" "$S"
ls -lh "$OUT"
sha256sum "$OUT" | tee "$OUT.sha256"

# Prueba: montar y validar que apt puede leer el repo desde el ISO montado
mkdir -p /mnt/isotest
mount -o loop,ro "$OUT" /mnt/isotest
echo "--- contenido del ISO:"
ls /mnt/isotest | head
du -sh /mnt/isotest/pool
echo "--- indice:"
zcat /mnt/isotest/Packages.gz | grep -c '^Package:'
echo "--- user-data:"
head -5 /mnt/isotest/user-data
umount /mnt/isotest
