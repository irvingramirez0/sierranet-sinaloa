import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# csh no acepta '|' tecleado asi; usamos ejecucion con sh explicito
c.shell('sh -c "pfctl -sr > /tmp/q.txt"', pausa=0.55, espera=3.0)
c.shell('wc -l /tmp/q.txt', pausa=0.55, espera=1.5)
c.shell('grep -c SIERRANET /tmp/q.txt', pausa=0.55, espera=1.5)
c.captura('cap/v2/al1.png')
print('ok')
