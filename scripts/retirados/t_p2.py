import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# estamos en /cf/conf. El ISO esta en /mnt/cd (montado antes).
c.shell('cp /mnt/cd/pfsense-v2.xml config.xml', pausa=0.55, espera=3.0)
c.shell('wc -c config.xml', pausa=0.55, espera=1.5)
c.captura('cap/v2/z2.png')
print('ok')
