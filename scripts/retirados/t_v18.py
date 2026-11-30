import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep dnshaper -A20 /cf/conf/config.xml', pausa=0.55, espera=3.0)
c.captura('cap/v2/aq1.png')
print('ok')
