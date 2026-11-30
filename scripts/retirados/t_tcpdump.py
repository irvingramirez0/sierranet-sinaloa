import sys
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
# tcpdump en la VLAN 10: si llega algo desde .101, el problema es de vuelta.
c.shell('tcpdump -ni em8.10 -c 4 icmp', pausa=0.55, espera=14.0)
c.captura('cap/v2/dc1_tcpdump.png')
print('ok')
