#!/bin/sh
# SierraNet — Switch VLAN-aware 802.1Q (ejecutar desde el CD de paquetes)
mkdir -p /mnt/cd
mount -t iso9660 -o ro /dev/sr0 /mnt/cd 2>/dev/null || true

# Paquetes locales
apk add --allow-untrusted /mnt/cd/*.apk 2>&1 | tail -2

# Bridge con filtrado VLAN
ip link set br0 down 2>/dev/null || true
ip link del br0 2>/dev/null || true
ip link add name br0 type bridge vlan_filtering 1 vlan_default_pvid 1
ip link set br0 up

# Troncal hacia pfSense (eth0): todas las VLAN taggeadas
ip link set eth0 master br0
ip link set eth0 up
bridge vlan add dev eth0 vid 10,20,30,40,50

# Puertos de acceso
i=1
for vlan in 10 10 10 10 10 10 10 10 10 10 20 20 40 30; do
  ip link set eth$i master br0 2>/dev/null || true
  ip link set eth$i up
  bridge vlan add dev eth$i vid $vlan pvid untagged 2>/dev/null || true
  i=$((i+1))
done

# Puerto MGMT (eth15) en VLAN 30 (gestión)
ip link set eth15 master br0 2>/dev/null || true
ip link set eth15 up
bridge vlan add dev eth15 vid 30 pvid untagged 2>/dev/null || true

# Uplink a Internet (eth16) fuera del bridge: se queda como interfaz de gestión
ip link set eth16 up 2>/dev/null || true

# IP de gestión del propio switch en VLAN 30
ip addr add 10.10.30.250/24 dev br0 2>/dev/null || true

echo "=== VLANs ==="
bridge vlan show
echo "=== br0 ==="
ip -4 addr show br0
echo "=== pfSense ==="
ping -c 2 10.10.30.1
echo "=== SW-CORE LISTO ==="
