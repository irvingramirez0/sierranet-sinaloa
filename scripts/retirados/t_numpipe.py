import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Ver SOLO la zona de dnshaper con las lineas numeradas de pipe y name.
c.shell('grep -n "pipe>" /cf/conf/config.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/bl1.png')
print('ok')
