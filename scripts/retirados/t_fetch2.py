import http.server
import socketserver
import threading
import pathlib
import sys
import time

sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from canal import Canal

RAIZ = pathlib.Path(r'D:\SierraNet-ISP\cap\v2')


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(RAIZ), **k)

    def log_message(self, fmt, *args):
        print("[http]", fmt % args, flush=True)


httpd = socketserver.TCPServer(("0.0.0.0", 8123), Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
time.sleep(0.4)
print("HTTP en 0.0.0.0:8123", flush=True)

c = Canal('PFSENSE')
c.captura('cap/v2/g0.png')
c.shell('tfetch -q -o /tmp/b.xml http://192.168.99.100:8123/base.xml', pausa=0.14, espera=1.5)
time.sleep(6)
c.shell('ls -l /tmp/b.xml', pausa=0.14, espera=1.2)
c.captura('cap/v2/g1.png')
print('fin', flush=True)
