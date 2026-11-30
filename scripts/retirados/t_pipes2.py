import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('ls -l /tmp/rules.limiter', pausa=0.55, espera=1.5)
c.shell('wc -l /tmp/rules.debug', pausa=0.55, espera=1.5)
c.shell('grep -c SIER /tmp/rules.debug', pausa=0.55, espera=1.5)
c.shell('grep -c dnpipe /tmp/rules.debug', pausa=0.55, espera=1.5)
c.captura('cap/v2/bf1.png')
print('ok')
