import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# El filtro se genero antes de que las VLANs existieran. Forzamos su
# regeneracion ahora que em8.10/20/40 estan activas.
c.shell('pfctl -F all', pausa=0.55, espera=1.5)
c.captura('cap/v2/ai1.png')
print('ok')
