import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('grep -c SIERRANET /tmp/r.txt', pausa=0.55, espera=1.5)
c.shell('grep vlan /tmp/r.txt | wc -l', pausa=0.55, espera=1.5)
c.shell('grep -c block /tmp/r.txt', pausa=0.55, espera=1.5)
c.captura('cap/v2/ad1.png')
print('ok')
