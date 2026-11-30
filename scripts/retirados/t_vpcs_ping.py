import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# C-R01 esta en la VLAN 10 (10.10.10.101). Probamos:
#   1. su gateway (10.10.10.1) -> prueba que la VLAN 10 esta bien
#   2. otro cliente de la misma VLAN (10.10.10.107) -> prueba el switch
#   3. la gestion (10.10.30.1) -> prueba el inter-VLAN
c = Canal('C-R01')
c.shell('ping 10.10.10.1', pausa=0.35, espera=4.0)
c.captura('cap/v2/da1_gw.png')
c.shell('ping 10.10.10.107', pausa=0.35, espera=4.0)
c.captura('cap/v2/da2_peer.png')
c.shell('ping 10.10.30.1', pausa=0.35, espera=4.0)
c.captura('cap/v2/da3_mgmt.png')
print('ok')
