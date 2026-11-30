import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# A partir de aqui TODOS los comandos son cortos: el eco del terminal de
# pfSense trunca las lineas largas y eso corrompia los comandos anteriores.
c = Canal('PFSENSE')
c.key('c-c', 1.0)
c.key('ret', 0.6)
c.shell('cd /mnt/cd', pausa=0.15, espera=0.6)
c.shell('ls', pausa=0.15, espera=1.0)
c.captura('cap/v2/j1.png')
print('ok')
