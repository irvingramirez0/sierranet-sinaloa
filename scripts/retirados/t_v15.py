import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep -c dnpipe rules.debug', pausa=0.55, espera=1.5)
c.shell('dnctl pipe show', pausa=0.55, espera=2.5)
c.captura('cap/v2/an1.png')
print('ok')
