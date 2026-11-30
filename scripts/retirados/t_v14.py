import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Metodo mas simple: el propio pfSense escribe rules.debug. Se cuenta con wc
# sobre el fichero (comando corto, sin redirecciones ni tuberias).
c.shell('cd /tmp', pausa=0.55, espera=1.0)
c.shell('grep -c SIER rules.debug', pausa=0.55, espera=1.5)
c.captura('cap/v2/am1.png')
print('ok')
