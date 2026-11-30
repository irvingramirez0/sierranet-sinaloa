import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('ifconfig em8.10', pausa=0.55, espera=2.0)
c.captura('cap/v2/aa1.png')
print('ok')
