import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# comando corto, sin ampersand ni redirecciones
c.shell('cp /tmp/c.xml /tmp/c2.xml', pausa=0.14, espera=1.5)
c.shell('ls -l /tmp/c2.xml', pausa=0.14, espera=1.5)
c.captura('cap/v2/h1.png')
print('ok')
