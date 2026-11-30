import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# Tecleo lento (0.5 s/tecla), comandos cortos. Verificado que es lo unico fiable.
c = Canal('PFSENSE')
c.captura('cap/v2/v0.png')
c.shell('ifconfig', pausa=0.5, espera=3.0)
c.captura('cap/v2/v1_ifconfig.png')
print('ok')
