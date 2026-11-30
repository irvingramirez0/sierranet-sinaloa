import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# estamos en /etc. Ruta relativa corta para no truncar el eco.
c.shell('cd ../cf/conf', pausa=0.55, espera=1.2)
c.shell('pwd', pausa=0.55, espera=1.2)
c.shell('cp config.xml c.bak', pausa=0.55, espera=1.5)
c.shell('ls -l config.xml', pausa=0.55, espera=1.5)
c.captura('cap/v2/z1.png')
print('ok')
