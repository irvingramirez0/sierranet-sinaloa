import sys
import time
sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

c = Canal('PFSENSE')
print(c.comando_monitor_externo("eject -f ide1-cd0"))
print(c.comando_monitor_externo("info block"))
