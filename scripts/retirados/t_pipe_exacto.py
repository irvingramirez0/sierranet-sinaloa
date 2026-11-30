import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Ver SOLO las lineas del pipe LL_HOGAR (grep -A8 sin '|', una sola vez)
c.shell('grep -A8 LL_HOGAR /cf/conf/config.xml', pausa=0.55, espera=3.0)
c.captura('cap/v2/bh1.png')
print('ok')
