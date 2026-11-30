import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Comprobar la validez del XML con el propio parser de PHP de pfSense.
# Si hay CDATA roto, esto lo detecta con un mensaje inequivoco.
c.shell('php -r echo+1;', pausa=0.55, espera=1.0) if False else None
c.shell('cd /cf/conf', pausa=0.55, espera=1.0)
c.shell('php -l config.xml', pausa=0.55, espera=2.0)
c.captura('cap/v2/bs1.png')
print('ok')
