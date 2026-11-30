import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# comprobar que el config EN EL ROUTER tiene nuestras reglas
c.shell('grep -c SIERRANET /cf/conf/config.xml', pausa=0.55, espera=2.0)
c.shell('grep -c filter /cf/conf/config.xml', pausa=0.55, espera=2.0)
c.shell('grep -c vlans /cf/conf/config.xml', pausa=0.55, espera=2.0)
c.captura('cap/v2/af1.png')
print('ok')
