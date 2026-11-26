# Guía del switch de distribución (SW-CORE)

> **Nodo:** SW-CORE · **Imagen:** alpine-3.21-cloudinit.qcow2 · **Consola:** telnet
> **Rol:** bridge Linux VLAN-aware (802.1Q) + espejo de puerto hacia el NMS

## 1. Arranque con cloud-init

El nodo se crea en `build_topology.py` con 16 adaptadores y el seed `gns3\images\seed-switch.iso`
como CD-ROM (`python scripts\attach_seed.py --node SW-CORE --iso gns3\images\seed-switch.iso`).

Al arrancar, cloud-init aplica `/etc/local.d/switch.start`, que crea:

- `br0` con `vlan_filtering 1`.
- `eth0` como troncal (vids 10, 20, 30, 40, 50 tagged).
- `eth1..eth10` acceso VLAN 10 (pvid untagged).
- `eth11, eth12` acceso VLAN 20.
- `eth13` acceso VLAN 40 (servidor de servicios).
- `eth14` acceso VLAN 30 (NMS) + espejo de tráfico.
- `eth15` libre (expansión).

## 2. Verificación

Dentro de la consola del switch (login `sierra`, o `root`):

```sh
cat /var/log/switch-vlans.txt
bridge vlan show
```

Salida esperada (extracto):

```
port    vlan-id
eth0    10 PVID Egress Untagged
eth0    20 30 40 50
eth1    10 PVID Egress Untagged
...
eth14   30 PVID Egress Untagged
```

Comprobar el espejo:

```sh
tc qdisc show dev br0
tc filter show dev br0 parent ffff:
```

## 3. Mapa de puertos ↔ nodo

| Puerto | Nodo | VLAN |
|---|---|---|
| eth0 | PFSENSE | troncal |
| eth1..eth10 | C-R01..C-R10 | 10 |
| eth11 | C-N01 | 20 |
| eth12 | C-N02 | 20 |
| eth13 | SRV-SERVICIOS | 40 |
| eth14 | SRV-NMS | 30 (+ espejo) |
| eth15 | — | expansión |

## 4. Fallback del espejo

Si `matchall` no existe en el kernel del guest:

```sh
tc filter add dev br0 parent ffff: protocol all u32 match u32 0 0 \
  action mirred egress mirror dev eth14
```

Si tampoco hay `u32`, la alternativa documentada es capturar en SRV-NMS con `tcpdump -i eth0 -w`
sobre la interfaz del NMS y analizar el pcap en ntopng (modo lectura offline). Se documentará
en el doc 03 si ocurre.

## 5. Evidencias a capturar

`Evidencias\reportes\switch-vlans.txt` (salida de `bridge vlan show`) y
`Evidencias\capturas\switch\consola-bridge.png` (consola con la salida).
