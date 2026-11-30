import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

# Tecleo lento (0.5s/tecla): verificado que a mas velocidad se pierden caracteres.
c = Canal('PFSENSE')
c.captura('cap/v2/q0_antes.png')
print('ejecutando rc.reload_all (tarda) ...')
c.shell('./rc.reload_all', pausa=0.5, espera=45.0)
c.captura('cap/v2/q1_reload.png')
print('ok')
