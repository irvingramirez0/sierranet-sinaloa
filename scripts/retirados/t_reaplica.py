import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Limpiar las VLANs rotas (vlan10.10 etc.) y aplicar el config corregido.
c.shell('ifconfig vlan10_10 destroy', pausa=0.5, espera=1.2)
c.shell('ifconfig vlan20_20 destroy', pausa=0.5, espera=1.2)
c.shell('ifconfig vlan40_40 destroy', pausa=0.5, espera=1.2)
c.shell('cd /mnt/cd', pausa=0.5, espera=1.0)
c.shell('cp pfsense-v2.xml /cf/conf/config.xml', pausa=0.5, espera=2.5)
c.shell('wc -c /cf/conf/config.xml', pausa=0.5, espera=1.5)
c.captura('cap/v2/w1_copia.png')
print('copiado')
