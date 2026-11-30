import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# El CD estaba en uso, asi que umount fallo y mount dijo "Device busy":
# seguia montado el ISO ANTERIOR. Hay que salir de /mnt/cd y forzar.
c.shell('cd /', pausa=0.55, espera=1.0)
c.shell('umount -f /mnt/cd', pausa=0.55, espera=2.0)
c.shell('mount /mnt/cd', pausa=0.55, espera=2.0)
c.shell('md5 /mnt/cd/pfsense-v2.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/cd1.png')
print('ok')
