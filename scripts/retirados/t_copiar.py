import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Estamos en /cf/conf con /mnt/cd montado e integro (md5 ya verificado).
c.shell('cp /mnt/cd/pfsense-v2.xml config.xml', pausa=0.55, espera=3.0)
c.shell('md5 config.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/bc1.png')
print('ok')
