import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Si pfSense reconoce la interfaz, ifconfig muestra el nombre amigable.
c.shell('ifconfig em8.20', pausa=0.55, espera=2.0)
c.shell('ifconfig em8.40', pausa=0.55, espera=2.0)
c.captura('cap/v2/ah1.png')
print('ok')
