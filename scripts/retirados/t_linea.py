import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Localizar la linea donde empieza el pipe, sin ambiguedad
c.shell('grep -n dnshaper /cf/conf/config.xml', pausa=0.55, espera=2.0)
c.captura('cap/v2/bi1.png')
print('ok')
