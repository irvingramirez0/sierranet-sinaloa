import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('rm /tmp/config.cache', pausa=0.55, espera=1.2)
c.shell('cd /etc', pausa=0.55, espera=1.2)
print('recargando...')
c.shell('./rc.reload_all', pausa=0.55, espera=70.0)
c.captura('cap/v2/bd1.png')
print('ok')
