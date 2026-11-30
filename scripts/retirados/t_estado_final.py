import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep -c SIER /tmp/rules.debug', pausa=0.55, espera=2.0)
c.shell('grep -c BLOCK /tmp/rules.debug', pausa=0.55, espera=2.0)
c.shell('ifconfig em8.10', pausa=0.55, espera=2.5)
c.captura('cap/v2/ci1.png')
print('ok')
