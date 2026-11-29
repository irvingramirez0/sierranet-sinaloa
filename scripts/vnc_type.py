"""Escribe texto en una consola VNC de GNS3 enviando keysyms X11 explícitos.

Motivo: `vncdotool type` corrompe los caracteres que requieren SHIFT en la
consola de pfSense sobre QEMU (_, *, |, >, @, (, ), "): el servidor VNC de QEMU
interpreta los bytes como keysyms X11, no como keycodes evdev.

Aquí se envía el keysym correcto para cada carácter, con Shift cuando la
tecla lo necesita.

Uso:
  python scripts/vnc_type.py 5900 "comando a escribir" [--pause 0.8]
  python scripts/vnc_type.py 5900 --file comandos.txt
"""
import argparse
import sys
import time

from vncdotool import api

SHIFT_MASK = 0xFFE1  # XK_Shift_L

# carácter -> (keysym, necesita_shift)
CHARS: dict[str, tuple[int, bool]] = {}

# Letras: keysym = codepoint ASCII
for c in 'abcdefghijklmnopqrstuvwxyz':
    CHARS[c] = (ord(c), False)
for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
    CHARS[c] = (ord(c), True)

# Dígitos
for c in '0123456789':
    CHARS[c] = (ord(c), False)

# Símbolos que se escriben sin shift
for c in ('-', '=', '[', ']', ';', "'", '`', ',', '.', '/', '\\', ' '):
    CHARS[c] = (ord(c), False)

# Símbolos que comparten tecla con shift (teclado US)
SHIFTED = {
    '_': ord('-'), '+': ord('='), '{': ord('['), '}': ord(']'),
    ':': ord(';'), '"': ord("'"), '~': ord('`'), '<': ord(','),
    '>': ord('.'), '?': ord('/'), '|': ord('\\'),
    # Números con Shift (teclado US): necesarios para shell de pfSense/FreeBSD
    '!': ord('1'), '@': ord('2'), '#': ord('3'), '$': ord('4'),
    '%': ord('5'), '^': ord('6'), '&': ord('7'), '*': ord('8'),
    '(': ord('9'), ')': ord('0'),
}
for c, base in SHIFTED.items():
    CHARS[c] = (base, True)

CHARS['\n'] = (0xFF0D, False)  # XK_Return


def send_char(proto, ch: str) -> None:
    if ch not in CHARS:
        raise ValueError(f"carácter no soportado: {ch!r} (U+{ord(ch):04X})")
    sym, need_shift = CHARS[ch]
    if need_shift:
        proto.keyEvent(SHIFT_MASK, down=True)
    proto.keyEvent(sym, down=True)
    proto.keyEvent(sym, down=False)
    if need_shift:
        proto.keyEvent(SHIFT_MASK, down=False)


def connect(port: int, retries: int = 50):
    conn = api.connect(f'127.0.0.1::{port}')
    for _ in range(retries):
        if conn.protocol is not None:
            time.sleep(0.4)
            return conn
        time.sleep(0.2)
    return conn


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('port', type=int, help='puerto VNC (5900, 5905, 5906…)')
    ap.add_argument('text', nargs='?', help='texto a escribir')
    ap.add_argument('--file', help='archivo con líneas a escribir')
    ap.add_argument('--pause', type=float, default=0.8, help='pausa entre líneas')
    ap.add_argument('--chdelay', type=float, default=0.02,
                    help='pausa por carácter (QEMU VNC pierde teclas si se envían muy rápido)')
    args = ap.parse_args()

    if args.file:
        with open(args.file, encoding='utf-8') as fh:
            lines = [ln.rstrip('\n') for ln in fh if ln.strip()]
    elif args.text is not None:
        lines = [args.text]
    else:
        ap.error('indica texto o --file')

    conn = connect(args.port)
    proto = conn.protocol
    if proto is None:
        print('ERROR: no se pudo conectar por VNC', file=sys.stderr)
        return 1

    for line in lines:
        for ch in line:
            send_char(proto, ch)
            time.sleep(args.chdelay)
        send_char(proto, '\n')
        time.sleep(args.pause)
    print(f'escritas {len(lines)} líneas en el puerto {args.port}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
