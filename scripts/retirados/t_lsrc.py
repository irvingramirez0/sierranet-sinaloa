import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('ls /etc/rc.*', pausa=0.20, espera=1.5)
c.captura('cap/v2/o1.png')
print('ok')
