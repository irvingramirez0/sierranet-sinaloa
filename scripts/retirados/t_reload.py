import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('rm /tmp/config.cache', pausa=0.20, espera=1.0)
c.shell('ls /tmp/config.cache', pausa=0.20, espera=1.2)
c.captura('cap/v2/l1_cache.png')
print('cache borrado; recargando...')
c.shell('/etc/rc.reload_all', pausa=0.15, espera=28.0)
c.captura('cap/v2/l2_reload.png')
print('ok')
