import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Cuantas veces aparece dnshaper y pipe tras la reescritura de pfSense
c.shell('grep -c dnshaper /cf/conf/config.xml', pausa=0.55, espera=1.5)
c.shell('grep -c pipe /cf/conf/config.xml', pausa=0.55, espera=1.5)
c.shell('wc -c /cf/conf/config.xml', pausa=0.55, espera=1.5)
c.captura('cap/v2/bk1.png')
print('ok')
