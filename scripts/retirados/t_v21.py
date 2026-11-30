import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('tail -25 /tmp/PHP_errors.log', pausa=0.55, espera=3.0)
c.captura('cap/v2/at1.png')
print('ok')
