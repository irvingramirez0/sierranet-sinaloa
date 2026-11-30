import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('pfctl -sr > /tmp/r.txt', pausa=0.55, espera=2.0)
c.shell('wc -l /tmp/r.txt', pausa=0.55, espera=1.5)
c.captura('cap/v2/ab1.png')
print('ok')
