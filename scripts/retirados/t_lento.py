import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# Pausa de 0.5s por tecla: el eco por VGA pierde pulsaciones si se va rapido.
# Los comandos, ademas, van partidos en trozos cortos.
c = Canal('PFSENSE')
c.shell('cd /etc', pausa=0.5, espera=1.2)
c.captura('cap/v2/p_a.png')
c.shell('ls rc.reload_all', pausa=0.5, espera=1.5)
c.captura('cap/v2/p_b.png')
print('ok')
