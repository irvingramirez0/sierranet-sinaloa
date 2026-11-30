import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# Reaplicacion del config corregido. Todos los comandos son cortos a proposito:
# el eco de pfSense trunca las lineas largas y corrompe el tecleo.
c = Canal('PFSENSE')

c.comando_monitor('change ide1-cd0 D:/SierraNet-ISP/gns3/images/pfsense-v2.iso', 1.5)
c.shell('umount /mnt/cd', pausa=0.20, espera=1.0)
c.shell('mount -t cd9660 /dev/cd0 /mnt/cd', pausa=0.20, espera=1.5)
c.shell('cd /mnt/cd', pausa=0.20, espera=0.6)
c.shell('ls', pausa=0.20, espera=1.2)
c.captura('cap/v2/m1_iso.png')

c.shell('cp pfsense-v2.xml /cf/conf/config.xml', pausa=0.20, espera=2.5)
c.shell('wc -c /cf/conf/config.xml', pausa=0.20, espera=1.2)
c.captura('cap/v2/m2_copia.png')

c.shell('rm /tmp/config.cache', pausa=0.20, espera=1.0)
c.captura('cap/v2/m3_cache.png')

print('recargando...')
c.shell('/etc/rc.reload_all', pausa=0.15, espera=30.0)
c.captura('cap/v2/m4_reload.png')
print('ok')
