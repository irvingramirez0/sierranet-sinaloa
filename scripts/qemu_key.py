"""Teclea texto en la consola de un invitado por el monitor QEMU.

Motivo: la consola VNC de GNS3 pierde y corrompe caracteres cuando se envian
rapido (se han visto lineas como "MOUNT_T CD" en vez de "mount -t cd9660").
El monitor QEMU acepta `sendkey` con nombres de tecla, que llegan al invitado
como eventos de teclado reales, sin depender del estado del cliente VNC.

USO
  python -I scripts\\qemu_key.py --node PFSENSE --text "mount -t cd9660 /dev/cd0 /mnt"
  python -I scripts\\qemu_key.py --node PFSENSE --file cap/comandos.txt --pause 0.8
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qemu_mon

# Mapa caracter -> nombre de tecla de QEMU. `sendkey` solo acepta nombres
# (a, shift-a, ret, slash...), no caracteres literales.
#
# IMPORTANTE: la distribucion de teclado del invitado es la ESPAÑOLA, no la US.
# Lo comprobamos en vivo: enviar "shift-minus" para escribir "_" produjo "-"
# (en español "-" ES la tecla con shift), y "shift-7" produjo "/" (tecla 7 =
# "/"  con shift). Equivalencias usadas aqui:
#   "_" = tecla minus SIN shift        "-" = shift-minus
#   "/" = shift-7                      "(" = shift-8
#   "-" = shift-minus                  "." = punto
# Si en algun momento se cambia el teclado del invitado, este mapa deja de ser
# valido: verificar con `kbdcontrol -d` dentro de pfSense.
PLAIN = {
    " ": "spc", ".": "dot", ",": "comma", "-": "minus", "-": "minus",
    "=": "equal", ";": "semicolon", "'": "apostrophe", "[": "bracket_left",
    "]": "bracket_right", "\\": "backslash", "`": "grave_accent",
    "\n": "ret", "\t": "tab", "_": "shift-minus",
    "/": "slash", "&": "shift-7",
}
# Teclado ESPAÑOL (verificado en vivo con screendump, 2026-11-29):
#   "-" = tecla minus SIN shift        "_" = shift-minus
#   "/" = tecla slash SIN shift        "&" = shift-7      "7" = tecla 7 sin shift
#   "(" = shift-8   ")" = shift-9      ":" = shift-dot    '"' = shift-2
#   "=" = shift-0   "+" = shift-equal
# La version anterior ponia "/" = shift-7, que en español produce "&" (y al
# enviarlo como nombre de tecla QEMU se perdia): por eso todo comando con
# rutas absolutas llegaba corrupto ("&conf.default" y "_c").
SHIFTED = {
    "+": "equal", "=": "0", ":": "dot", '"': "2",
    "{": "bracket_left", "}": "bracket_right", "|": "1", "~": "grave_accent",
    "!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6",
    "*": "plus", "(": "8", ")": "9", "<": "comma", ">": "dot", "?": "slash",
}


def tecla(ch: str) -> str | None:
    # Compatibilidad con los nombres de evento del monitor QEMU. Sin esto,
    # no habia forma de enviar ctrl-c, y ctrl-c es la unica tecla que saca a
    # `more` (el paginador de FreeBSD) cuando ha secuestrado el teclado: el
    # prompt deja de ejecutar ordenes aunque las letras se vean en pantalla.
    if ch in ("ctrl-c", "ctrl-u", "ctrl-d", "ctrl-z", "ctrl-l", "ctrl-a",
              "ctrl-e", "ctrl-w", "ctrl-r", "esc", "tab", "backspace",
              "delete", "ret", "spc", "up", "down", "left", "right",
              "home", "end", "pgup", "pgdn", "kp_enter"):
        return ch
    if ch.isdigit():
        return ch
    if ch.isalpha():
        return ch if ch.islower() else "shift-" + ch.lower()
    # SHIFTED se consulta ANTES que PLAIN: una tecla ya resuelta como
    # "shift-7" o "minus" tiene prioridad sobre la version sin shift.
    if ch in SHIFTED:
        return "shift-" + SHIFTED[ch]
    if ch in PLAIN:
        return PLAIN[ch]
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="SierraNet-ISP")
    ap.add_argument("--node", required=True)
    ap.add_argument("--text")
    ap.add_argument("--file")
    ap.add_argument("--pause", type=float, default=0.5, help="pausa entre lineas")
    ap.add_argument("--delay", type=float, default=0.12, help="pausa entre teclas")
    args = ap.parse_args()

    if args.file:
        lineas = [l.rstrip("\n") for l in open(args.file, encoding="utf-8") if l.strip()]
    elif args.text:
        lineas = [args.text]
    else:
        ap.error("indica --text o --file")

    port = qemu_mon.find_monitor_port(args.project, args.node)
    if port is None:
        raise SystemExit("no encuentro el monitor (¿nodo arrancado?)")

    import socket
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        s.settimeout(2)
        time.sleep(0.4)
        try:
            while s.recv(65536):
                break
        except socket.timeout:
            pass

        def enviar(cmd: str) -> None:
            s.sendall((cmd + "\n").encode())
            time.sleep(args.delay)
            try:
                while s.recv(65536):
                    pass
            except socket.timeout:
                pass

        for linea in lineas:
            for ch in linea:
                k = tecla(ch)
                if k is None:
                    print(f"  omitido: {ch!r}", file=sys.stderr)
                    continue
                enviar(f"sendkey {k}")
            enviar("sendkey ret")
            print(f"  enviado: {linea}")
            time.sleep(args.pause)
    return 0


if __name__ == "__main__":
    sys.exit(main())
