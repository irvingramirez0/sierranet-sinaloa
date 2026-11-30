import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Aplicar el config por el mismo camino que usa la WebGUI al pulsar "Apply"
# (script oficial del propio pfSense), no a mano.
c.shell('cd /etc', pausa=0.55, espera=1.0)
c.shell('./rc.filter_configure_sync', pausa=0.55, espera=40.0)
c.captura('cap/v2/bn1.png')
print('ok')
