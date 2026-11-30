import http.server
import socketserver
import threading
import pathlib
import sys
import time

sys.path.insert(0, r'D:\SierraNet-ISP\scripts')
from consola import Consola

RAIZ = pathlib.Path(r'D:\SierraNet-ISP\cap\v2')


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(RAIZ), **k)

    def log_message(self, fmt, *args):
        print("[http]", fmt % args, flush=True)


httpd = socketserver.TCPServer(("127.0.0.1", 8123), Handler)
t = threading.Thread(target=httpd.serve_forever, daemon=True)
t.start()
time.sleep(0.5)
print("HTTP en 8123", flush=True)

c = Consola('PFSENSE')
# conexion sin redirecciones de shell: tfetch escribe el archivo el mismo
c.linea('tfetch -q -o /tmp/base.xml http://192.168.99.100:8123/base.xml', espera=4.0)
c.linea('ls -l /tmp/base.xml', espera=1.2)
c.captura('cap/v2/tfetch.png')
print('captura lista', flush=True)
