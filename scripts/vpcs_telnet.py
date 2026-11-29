"""Cliente telnet minimo para las consolas VPCS de GNS3.

El proxy de gns3server (el puerto que reporta la API) habla TELNET con
negociacion de opciones. Un socket raw recibe IAC bytes y no ve el prompt.

Este modulo responde WONT/DONT a toda negociacion, que es lo que hace
`telnet` de linea de comandos, y limpia las secuencias IAC de la salida.
"""
import socket
import time

IAC = 0xFF
DONT = 0xFE
DO = 0xFD
WONT = 0xFC
WILL = 0xFB
SB = 0xFA
SE = 0xF0


def _strip_iac(data: bytes) -> bytes:
    """Quita las secuencias IAC de la salida para poder leer texto."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == IAC and i + 1 < n:
            cmd = data[i + 1]
            if cmd in (DO, DONT, WILL, WONT):
                i += 3
                continue
            if cmd == SB:
                j = data.find(bytes([IAC, SE]), i + 2)
                i = (j + 2) if j >= 0 else n
                continue
            i += 2
            continue
        out.append(b)
        i += 1
    return bytes(out)


def _reply(proto: socket.socket, data: bytes) -> None:
    """Contesta la negociacion: rechaza todo lo que pida el servidor."""
    i = 0
    n = len(data)
    while i < n - 1:
        if data[i] == IAC:
            cmd = data[i + 1]
            if cmd == DO:
                proto.sendall(bytes([IAC, WONT, data[i + 2]]))
                i += 3
                continue
            if cmd == WILL:
                proto.sendall(bytes([IAC, DONT, data[i + 2]]))
                i += 3
                continue
        i += 1


def open_console(host: str, port: int, timeout: float = 10.0) -> socket.socket:
    s = socket.create_connection((host, port), timeout=timeout)
    s.settimeout(1.0)
    return s


def read_available(s: socket.socket, seconds: float) -> str:
    end = time.time() + seconds
    buf = bytearray()
    while time.time() < end:
        try:
            chunk = s.recv(8192)
            if not chunk:
                break
            _reply(s, chunk)
            buf += _strip_iac(chunk)
        except socket.timeout:
            continue
        except OSError:
            break
    return buf.decode("utf-8", "replace")


def run_commands(host: str, port: int, commands: list[str],
                 settle: float = 0.6) -> str:
    s = open_console(host, port)
    try:
        read_available(s, 1.5)
        total = []
        for cmd in commands:
            s.sendall((cmd + "\r\n").encode())
            total.append(read_available(s, settle))
        return "".join(f"\n--- {c} ---\n{t}" for c, t in zip(commands, total))
    finally:
        try:
            s.close()
        except OSError:
            pass


if __name__ == "__main__":
    import sys

    port = int(sys.argv[1])
    cmds = sys.argv[2:] or ["show ip"]
    print(run_commands("127.0.0.1", port, cmds))
