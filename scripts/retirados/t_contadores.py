import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.key('c-c', 2.0)
c.key('ret', 1.0)
# Los contadores de la regla revelan si los paquetes llegan al firewall.
c.shell('pfctl -vvsr', pausa=0.55, espera=5.0)
c.captura('cap/v2/de1.png')
print('ok')
