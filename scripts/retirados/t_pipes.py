import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('dnctl pipe show', pausa=0.55, espera=3.0)
c.captura('cap/v2/be1.png')
print('ok')
