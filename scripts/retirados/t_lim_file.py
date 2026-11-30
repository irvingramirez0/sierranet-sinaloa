import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('ls -l /tmp/rules.limiter', pausa=0.55, espera=2.0)
c.captura('cap/v2/bq1.png')
print('ok')
