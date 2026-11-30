import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep -c SIERRANET /tmp/rules.debug', pausa=0.55, espera=2.0)
c.shell('wc -l /tmp/rules.debug', pausa=0.55, espera=1.5)
c.captura('cap/v2/ag1.png')
print('ok')
