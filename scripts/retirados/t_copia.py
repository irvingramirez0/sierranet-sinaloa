import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# estamos en /mnt/cd
c.shell('cp pfsense-v2.xml /cf/conf/config.xml', pausa=0.20, espera=2.5)
c.shell('wc -c /cf/conf/config.xml', pausa=0.20, espera=1.5)
c.captura('cap/v2/k1.png')
print('ok')
