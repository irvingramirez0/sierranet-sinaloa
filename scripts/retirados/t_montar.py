import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.key('c-c', 1.0)
c.key('ret', 1.0)
# Montar el ISO y comprobar contenido. Todo con comandos cortos.
c.shell('mount -t cd9660 /dev/cd0 /mnt/cd', pausa=0.55, espera=2.0)
c.shell('ls /mnt/cd', pausa=0.55, espera=1.5)
c.shell('md5 /mnt/cd/pfsense-v2.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/bb1.png')
print('ok')
