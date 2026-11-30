# Guía de los routers ISP (ISP-A / ISP-B / ISP-C)

> **Nodos:** ISP-A, ISP-B, ISP-C · **Imagen:** alpine-3.21-cloudinit.qcow2 · **Consola:** telnet
> **Rol:** proveedores simulados con NAT hacia el host; A y B en balanceo, C en failover

## 1. Direccionamiento

| Nodo | eth0 (hacia PFSENSE) | eth1 (hacia NAT-OUT) | Rol |
|---|---|---|---|
| ISP-A | 100.64.10.1/30 | DHCP del host | Balanceo tier 1 |
| ISP-B | 100.64.20.1/30 | DHCP del host | Balanceo tier 1 |
| ISP-C | 100.64.30.1/30 | DHCP del host | Failover tier 2 |

pfSense toma `.2` en cada red WAN. El orden de adaptadores se verificó en el
`.gns3`: el `adapter 0` de cada ISP va a PFSENSE y el `adapter 1` a NAT-OUT.
El NAT de cada ISP sale por **eth1** (`iptables -t nat -o eth1 -j MASQUERADE`),
que es el adaptador que llega al host.

## 2. Arranque con cloud-init

Cada ISP tiene su seed (`seed-isp-a.iso`, `seed-isp-b.iso`, `seed-isp-c.iso`) montado como CD-ROM.
`/etc/local.d/isp.start` hace:

1. `net.ipv4.ip_forward=1`
2. IP `100.64.x.1/30` en `eth1`
3. `MASQUERADE` de `eth1` → `eth0`
4. Reglas FORWARD (incluido estado establecido/relacionado)

## 3. Verificación

En la consola del ISP (login `sierra`):

```sh
ip -br addr show eth0 eth1
ip route
cat /var/log/isp-ready.txt
```

Esperado: `eth1  UP  100.64.10.1/30`, ruta default por `eth0`.

Desde pfSense (*Diagnostics → Ping*): `ping 100.64.10.1` responde.

## 4. Simulación de caída de proveedor

Tres formas, de menos a más realista:

1. **Apagar el nodo** (API):
   ```python
   python -c "from scripts.gns3_env import api; ns=api('GET','/projects/SierraNet-ISP/nodes'); n=[x for x in ns if x['name']=='ISP-A'][0]; api('POST', f\"/projects/SierraNet-ISP/nodes/{n['node_id']}/stop\")"
   ```
2. **Tumbar el enlace** (dentro del ISP): `ip link set eth1 down`
3. **Bloquear el tráfico** (iptables): `iptables -I FORWARD -i eth1 -j DROP`

Registrar el tiempo de recuperación de pfSense (debe conmutar a ISP-C en < 60 s, SLA ≤ 2 h / alerta ≤ 15 min).

## 5. Evidencias

- `Evidencias\reportes\isps-verificacion.txt` — salida de `ip -br addr` de los 3.
- `Evidencias\capturas\isps\consola-isp-a.png` — consola con NAT configurado.
- `Evidencias\reportes\caso-01.txt` — caída de ISP-A y conmutación (caso FCAPS 1).
