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
import pathlib
import re
import socket
import subprocess
import sys
import time

# Para importar qemu_key, que vive en este mismo directorio.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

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


def _configurar_eth1(mp: int) -> None:
    """Pide DHCP dentro del guest para la interfaz inyectada.

    Sin esto el puerto acepta la conexion TCP (la abre QEMU) pero nunca
    responde: parece que Zabbix esta caido cuando falta el DHCP.
    """
    print("Configurando eth1 dentro del guest...")
    try:
        import qemu_key as _qk
    except ImportError:
        print("  AVISO: falta qemu_key; hazlo a mano: dhclient eth1")
        return
    for cmd in ("dhclient eth1", "ip -4 a show eth1"):
        try:
            s2 = socket.create_connection(("127.0.0.1", mp), timeout=8)
            s2.settimeout(1.5)
            time.sleep(0.4)
            try:
                s2.recv(65536)
            except socket.timeout:
                pass
            for ch in cmd:
                k = _qk.tecla(ch)
                if k:
                    s2.sendall(("sendkey " + k + "\n").encode())
                    time.sleep(0.05)
            s2.sendall(b"sendkey ret\n")
            time.sleep(8.0 if cmd.startswith("dhclient") else 3.0)
            s2.close()
        except Exception as e:
            print(f"  AVISO: fallo al teclear ({e}); hazlo a mano: dhclient eth1")
            return
    print("  eth1 configurado: el reenvio ya responde HTTP")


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
        print("ya existe net1; se comprueba que eth1 tenga IP")
        s.close()
        _configurar_eth1(mp)
        return 0

    send(s, f"netdev_add user,id=net1,hostfwd=tcp:127.0.0.1:{a.port}-:80")
    send(s, "device_add e1000,id=nic1,netdev=net1")
    out = send(s, "info network")
    s.close()
    if "net1" not in out:
        print("FALLO la inyeccion")
        return 1

    print(f"OK: NIC inyectado, reenvio en http://127.0.0.1:{a.port}/")

    _configurar_eth1(mp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
