import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# grep con -A3 no escapa '|'. Para ver el literal usamos od/cat de una linea.
c.shell('sed -n /gateway_group/,+4p /cf/conf/config.xml', pausa=0.55, espera=3.0)
c.captura('cap/v2/av1.png')
print('ok')
