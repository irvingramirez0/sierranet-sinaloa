# ESQUEMA de prueba

## 2. Subredes

| Zona | VLAN | CIDR | IP pfSense | Prefijo | Gateway nombre | Gateway IP | Interfaz lógica | Interfaz física | Pool desde | Pool hasta |
|---|---|---|---|---|---|---|---|---|---|---|
| Residencial | 10 | 10.10.10.0 | 10.10.10.1 | 24 | - | - | vlan10 | em8.10 | 10.10.10.120 | 10.10.10.200 |

## 5. Clientes

| Host | IP | MAC | Plan | Limiter | Puerto | VLAN |
|---|---|---|---|---|---|---|
| C-R01 | 10.10.10.101 | 02:00:00:00:10:01 | **Hogar** | `LL_HOGAR` | p1 | 10 |
