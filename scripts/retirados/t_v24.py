import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Comparar tamanos: si el del router es menor, la copia perdio bytes.
c.shell('wc -c /cf/conf/config.xml', pausa=0.55, espera=1.5)
c.shell('wc -c /mnt/cd/pfsense-v2.xml', pausa=0.55, espera=1.5)
c.captura('cap/v2/aw1.png')
print('ok')
