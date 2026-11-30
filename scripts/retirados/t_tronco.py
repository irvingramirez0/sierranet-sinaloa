import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Comprobar que em8 (el tronco) esta UP y que la VLAN 10 tiene trafico
c.shell('ifconfig em8', pausa=0.55, espera=2.0)
c.captura('cap/v2/db1_em8.png')
c.shell('ifconfig em8.10', pausa=0.55, espera=2.0)
c.captura('cap/v2/db2_vlan10.png')
print('ok')
