import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('ls -l /tmp/rules.limiter', pausa=0.55, espera=1.5)
c.shell('cat /tmp/rules.limiter', pausa=0.55, espera=3.0)
c.captura('cap/v2/as1.png')
print('ok')
