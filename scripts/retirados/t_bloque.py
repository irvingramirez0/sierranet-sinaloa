import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# Extraer SOLO el bloque dnshaper a base64 en trozos cortos y leerlo.
# Si el bloque es de ~1 KB, son ~24 lineas de 55 caracteres.
c.shell('sed -n 250,320p /cf/conf/config.xml > /tmp/d.txt', pausa=0.55, espera=2.0)
c.shell('wc -c /tmp/d.txt', pausa=0.55, espera=1.5)
c.shell('cat /tmp/d.txt', pausa=0.55, espera=3.0)
c.captura('cap/v2/br1.png')
print('ok')
