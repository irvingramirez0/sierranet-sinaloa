"""Inyecta un NIC user-mode con reenvio de puerto en SRV-NMS.

Motivo: el host Windows no tiene ruta al laboratorio (10.10.30.0/24 vive en
GNS3). El unico acceso al frontend de Zabbix es el NAT de QEMU. Ese NIC se
.injecta por el monitor QMP y se pierde en cada reinicio de la VM, asi que tras
cada arranque hay que volver a crearlo.

Se usa el puerto 28080 (no 18080) porque las VPCS de GNS3 toman puertos UDP en
el rango 10042-10123 y colisionan con otros servicios si se reutiliza 18080.

Uso:
  python scripts/nms_nic.py            # inyecta en 28080
  python scripts/nms_nic.py --port 28080
"""
import argparse
import re
import socket
import subprocess
import sys
import time

NMS_UUID = "f587f8a5-3181-4dc6-a70f-cf57a47b8484"


def monitor_port() -> int:
    ps = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='qemu-system-x86_64.exe'\" | "
         "ForEach-Object { $_.CommandLine }"],
        capture_output=True, text=True).stdout
    for line in ps.splitlines():
        if NMS_UUID in line:
            m = re.search(r"-monitor\s+tcp:127\.0\.0\.1:(\d+)", line)
            if m:
                return int(m.group(1))
    raise SystemExit("SRV-NMS no esta en ejecucion (no se encontro su monitor QEMU)")


def send(sock, cmd: str, wait: float = 1.0) -> str:
    sock.sendall((cmd + "\n").encode())
    time.sleep(wait)
    try:
        return sock.recv(65535).decode(errors="replace")
    except Exception:
        return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=28080)
    a = ap.parse_args()

    mp = monitor_port()
    print(f"monitor QEMU de SRV-NMS en 127.0.0.1:{mp}")
    s = socket.create_connection(("127.0.0.1", mp), timeout=5)
    time.sleep(1)
    s.settimeout(2)
    try:
        s.recv(65535)
    except Exception:
        pass

    # Evita duplicar si ya existe
    net = send(s, "info network")
    if "net1" in net:
        print("ya existe net1; no se vuelve a crear")
        s.close()
        return 0

    send(s, f"netdev_add user,id=net1,hostfwd=tcp:127.0.0.1:{a.port}-:80")
    send(s, "device_add e1000,id=nic1,netdev=net1")
    out = send(s, "info network")
    s.close()
    if "net1" in out:
        print(f"OK: NIC inyectado, frontend en http://127.0.0.1:{a.port}/")
        print("Falta dentro del guest: ip link set eth1 up && dhclient -1 eth1")
        return 0
    print("FALLO la inyeccion")
    return 1


if __name__ == "__main__":
    sys.exit(main())
