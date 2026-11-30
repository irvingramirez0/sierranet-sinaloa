import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# QEMU cachea el ISO. Hay que expulsar, verificar que quedo vacio e insertar
# de nuevo. Si no, sigue sirviendo el archivo anterior (paso el 29-nov).
c.comando_monitor('eject -f ide1-cd0', 2.0)
salida = c.comando_monitor('info block', 1.5)
vacio = 'ide1-cd0: [not inserted]' in salida
print('eject OK' if vacio else 'eject FALLO: sigue insertado')
c.comando_monitor('change ide1-cd0 D:/SierraNet-ISP/gns3/images/pfsense-v2.iso', 2.0)
salida = c.comando_monitor('info block', 1.5)
print('insert OK' if 'pfsense-v2.iso' in salida else 'insert FALLO')
c.shell('umount /mnt/cd', pausa=0.55, espera=1.5)
c.shell('mount -t cd9660 /dev/cd0 /mnt/cd', pausa=0.55, espera=2.0)
c.shell('md5 /mnt/cd/pfsense-v2.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/cc1.png')
print('ok')
