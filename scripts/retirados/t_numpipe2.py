import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# comillas simples: la doble se escribe como @ en el teclado espanol del invitado
c.shell("grep -n pipe /cf/conf/config.xml", pausa=0.55, espera=2.5)
c.captura('cap/v2/bm1.png')
print('ok')
