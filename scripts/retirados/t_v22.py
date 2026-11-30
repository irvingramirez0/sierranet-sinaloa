import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep -A3 gateway_group /cf/conf/config.xml', pausa=0.55, espera=3.0)
c.captura('cap/v2/au1.png')
print('ok')
