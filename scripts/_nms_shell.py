#!/usr/bin/env python3
"""Ejecuta comandos dentro de SRV-NMS tecleando por el monitor QEMU.

El reenvio 28080 solo expone el puerto 80 (HTTP). Para diagnostico hace falta
entrar al guest. Se teclea con qemu_key (0.55 s por tecla) para no corromper.
"""
import socket, sys, time, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import qemu_key as qk  # noqa: E402

MON = int(sys.argv[1]) if len(sys.argv) > 1 else 60345


def conectar():
    s = socket.create_connection(("127.0.0.1", MON), timeout=8)
    s.settimeout(1.5)
    time.sleep(0.6)
    try:
        s.recv(65536)
    except socket.timeout:
        pass
    return s


def enviar(s, cmd, espera=2.5, pausa=0.12):
    for ch in cmd:
        k = qk.tecla(ch)
        if k:
            s.sendall(("sendkey " + k + "\n").encode())
            time.sleep(pausa)
    s.sendall(b"sendkey ret\n")
    time.sleep(espera)


def main():
    cmds = sys.argv[2:]
    s = conectar()
    # Despertar la consola y quitar el paginador
    s.sendall(b"sendkey ret\n")
    time.sleep(1.0)
    for c in cmds:
        enviar(s, c)
    s.sendall(b"sendkey ret\n")
    time.sleep(1.5)
    s.close()
    print(f"enviados {len(cmds)} comandos a {MON}")


if __name__ == "__main__":
    main()
