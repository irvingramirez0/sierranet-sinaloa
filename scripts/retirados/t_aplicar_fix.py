import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal
import hashlib, pathlib

c = Canal('PFSENSE')

# 1. Copiar el config nuevo desde el ISO (ya montado con el archivo corregido)
c.shell('cd /cf/conf', pausa=0.55, espera=1.0)
c.shell('cp /mnt/cd/pfsense-v2.xml config.xml', pausa=0.55, espera=3.0)
c.shell('md5 config.xml', pausa=0.55, espera=2.5)
c.captura('cap/v2/ca1_copiado.png')

# 2. Aplicar
c.shell('rm /tmp/config.cache', pausa=0.55, espera=1.0)
c.shell('cd /etc', pausa=0.55, espera=1.0)
c.shell('./rc.reload_all', pausa=0.55, espera=60.0)
c.captura('cap/v2/ca2_reload.png')

# 3. Verificar el limiter
c.shell('ls -l /tmp/rules.limiter', pausa=0.55, espera=2.0)
c.shell('dnctl pipe show', pausa=0.55, espera=3.0)
c.captura('cap/v2/ca3_limiter.png')
print('ok')
