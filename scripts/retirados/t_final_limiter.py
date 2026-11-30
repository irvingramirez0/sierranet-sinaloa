import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
c.shell('cd /cf/conf', pausa=0.55, espera=1.0)
c.shell('cp /mnt/cd/pfsense-v2.xml config.xml', pausa=0.55, espera=3.0)
c.shell('md5 config.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/ce1_copiado.png')
c.shell('rm /tmp/config.cache', pausa=0.55, espera=1.0)
c.shell('cd /etc', pausa=0.55, espera=1.0)
c.shell('./rc.reload_all', pausa=0.55, espera=65.0)
c.captura('cap/v2/ce2_reload.png')
c.shell('ls /tmp/rules.limiter', pausa=0.55, espera=2.0)
c.captura('cap/v2/ce3_limiter.png')
print('ok')
