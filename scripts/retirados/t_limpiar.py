import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.key('c-c', 2.0)
c.key('ret', 1.0)
c.shell('pwd', pausa=0.5, espera=1.5)
c.captura('cap/v2/y1.png')
print('ok')
