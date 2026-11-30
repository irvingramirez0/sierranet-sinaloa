import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.key('ret', 0.5)
c.captura('cap/v2/r0.png')
# comprobar que el config es legible y cuantas interfaces hay
c.shell('wc -c /cf/conf/config.xml', pausa=0.5, espera=1.5)
c.shell('grep -c vlans /cf/conf/config.xml', pausa=0.5, espera=1.5)
c.captura('cap/v2/r1.png')
print('ok')
