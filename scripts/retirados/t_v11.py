import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# rc.filter_configure_sync regenera /tmp/rules.debug desde config.xml y lo
# carga. Es lo que usa el propio pfSense tras un cambio en el firewall.
c.shell('./rc.filter_configure_sync', pausa=0.55, espera=25.0)
c.captura('cap/v2/ai2.png')
print('ok')
