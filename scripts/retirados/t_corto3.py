import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# El eco de pfSense trunca las lineas largas. Todos los comandos van cortos.
c = Canal('PFSENSE')
c.key('c-c', 0.8)
c.key('ret', 0.8)
c.shell('cd /mnt/cd', pausa=0.20, espera=0.8)
c.shell('pwd', pausa=0.20, espera=0.8)
c.captura('cap/v2/j2.png')
print('ok')
