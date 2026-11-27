#!/bin/sh
# Configuración completa del SW-CORE (se ejecuta desde el CD de paquetes)
set -e
mkdir -p /mnt/cdrom
mount -t iso9660 -o ro /dev/sr0 /mnt/cdrom 2>/dev/null || mount -t iso9660 -o ro /dev/cdrom /mnt/cdrom 2>/dev/null || true

# Instalar paquetes locales
apk add --allow-untrusted /mnt/cdrom/*.apk 2>&1 | tail -3

# Bridge VLAN-aware en modo plano (sin filtrado: el tagging lo hace pfSense)
ip link set br0 down 2>/dev/null || true
ip link del br0 2>/dev/null || true
ip link add name br0 type bridge vlan_filtering 0 2>/dev/null || \
  (ip link add name br0 type bridge && echo 0 > /sys/class/net/br0/bridge/vlan_filtering 2>/dev/null || true)
ip link set br0 up

# Todos los puertos al bridge
for i in $(seq 0 16); do
  ip link set eth$i master br0 2>/dev/null || true
  ip link set eth$i up 2>/dev/null || true
done

# IP de gestión en el bridge
ip addr add 10.10.30.250/24 dev br0 2>/dev/null || true

# Verificación
echo "=== bridge ==="
bridge link show 2>/dev/null | head -20
echo "=== br0 IP ==="
ip -4 addr show br0
echo "=== vlan_filtering ==="
cat /sys/class/net/br0/bridge/vlan_filtering 2>/dev/null || echo "(no sysfs)"
echo "=== ping pfSense ==="
ping -c 2 10.10.30.1
echo "=== SW-CORE configurado ==="
