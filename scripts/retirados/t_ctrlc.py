import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.key('c-c', pausa=1.5)          # Ctrl+C: aborta el tfetch bloqueado
c.key('ret', pausa=0.8)
c.shell('echo PROMPT-LIBRE', pausa=0.14, espera=1.5)
c.captura('cap/v2/h3.png')
print('ok')
