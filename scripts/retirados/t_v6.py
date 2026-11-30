import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Ver la pantalla directamente, sin redirecciones de csh
c.shell('pfctl -a sierranet -sr', pausa=0.55, espera=2.5)
c.captura('cap/v2/ae1.png')
print('ok')
