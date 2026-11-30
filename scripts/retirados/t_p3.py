import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# estamos en /cf/conf
c.shell('rm /tmp/config.cache', pausa=0.55, espera=1.2)
c.shell('cd /etc', pausa=0.55, espera=1.2)
print('recargando (tarda ~1 min)...')
c.shell('./rc.reload_all', pausa=0.55, espera=60.0)
c.captura('cap/v2/z3_reload.png')
print('ok')
