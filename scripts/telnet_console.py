"""Cliente telnet mínimo para consolas GNS3 (negotiation IAC + login root/sierra)."""
import socket
import time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


def _negotiate(sock, data: bytes) -> bytes:
    """Responde la negociación IAC y devuelve el texto limpio."""
    out = bytearray()
    reply = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == IAC and i + 2 < len(data):
            cmd, opt = data[i + 1], data[i + 2]
            if cmd == WILL:
                reply += bytes([IAC, DO, opt])
            elif cmd == DO:
                reply += bytes([IAC, WILL, opt])
            elif cmd == WONT:
                reply += bytes([IAC, DONT, opt])
            elif cmd == DONT:
                reply += bytes([IAC, WONT, opt])
            i += 3
        else:
            if b != 13:  # strip CR
                out.append(b)
            i += 1
    if reply:
        sock.sendall(bytes(reply))
    return bytes(out)


def read_until(sock, marker: bytes, timeout: float = 30.0) -> bytes:
    sock.settimeout(2)
    buf = b""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buf += _negotiate(sock, chunk)
            if marker in buf:
                return buf
        except socket.timeout:
            if marker in buf:
                return buf
    return buf


def run_commands(port: int, commands: list[str], user: str = "root",
                 password: str = "sierra2026", wait_prompt: float = 20.0,
                 host: str = "127.0.0.1") -> str:
    s = socket.create_connection((host, port), timeout=15)
    transcript = ""
    # hasta el prompt de login
    login_prompt = read_until(s, b"login:", timeout=wait_prompt + 10)
    transcript += login_prompt.decode(errors="replace")
    s.sendall((user + "\r\n").encode())
    pw_prompt = read_until(s, b"assword:", timeout=5)
    transcript += pw_prompt.decode(errors="replace")
    if b"assword:" in pw_prompt:
        s.sendall((password + "\r\n").encode())
        read_until(s, b"#", timeout=8)
    else:
        # root sin contraseña ya está dentro
        pass
    for cmd in commands:
        s.sendall((cmd + "\r\n").encode())
        out = read_until(s, b"\x04__never__", timeout=6)
        transcript += f"\n$ {cmd}\n" + out.decode(errors="replace")
    s.close()
    return transcript


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1])
    cmds = sys.argv[2:] or ["ip -br addr show eth1", "cat /var/log/isp-ready.txt"]
    print(run_commands(port, cmds))
