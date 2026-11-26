"""Definiciones de plantillas, nodos y enlaces para el proyecto SierraNet.

Fuente única de la topología: build_topology.py consume estas constantes y
verifica que el proyecto GNS3 coincida exactamente con ellas.
"""

IMG = r"D:\SierraNet-ISP\gns3\images"

# Valores verificados empíricamente contra gns3server 2.2.61 + QEMU 11.1 (Task 0.3)
QEMU_BIN = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
QEMU_OPTIONS = "-accel whpx"

# Interfaz del host a la que se ata el nodo NAT-OUT cuando el nodo NAT
# integrado de GNS3 no está disponible (sin VMware/vmnet8). Se autodetecta
# con Get-NetIPConfiguration; este valor es solo el respaldo documentado.
NAT_OUT_IFACE_FALLBACK = "Wi-Fi"

TEMPLATES = {
    "pfsense": dict(name="pfSense 2.7.2", platform="x86_64", adapters=6,
                    ram=1024, hda_disk_image=rf"{IMG}\QEMU\empty100G.qcow2",
                    cdrom_image=rf"{IMG}\pfSense-CE-2.7.2-RELEASE-amd64.iso",
                    console_type="vnc", boot_priority="cd",
                    template_type="qemu"),
    "alpine-isp": dict(name="Alpine ISP", platform="x86_64", adapters=2,
                       ram=256, hda_disk_image=rf"{IMG}\alpine-3.21-cloudinit.qcow2",
                       console_type="telnet", template_type="qemu"),
    "alpine-switch": dict(name="Alpine Switch", platform="x86_64", adapters=16,
                          ram=256, hda_disk_image=rf"{IMG}\alpine-3.21-cloudinit.qcow2",
                          console_type="telnet", template_type="qemu"),
    "alpine-client": dict(name="Alpine Client", platform="x86_64", adapters=1,
                          ram=256, hda_disk_image=rf"{IMG}\alpine-3.21-cloudinit.qcow2",
                          console_type="telnet", template_type="qemu"),
    "ubuntu": dict(name="Ubuntu 24.04", platform="x86_64", adapters=1,
                   ram=3072, hda_disk_image=rf"{IMG}\ubuntu-24.04-server-cloudimg-amd64.qcow2",
                   console_type="telnet", template_type="qemu"),
    "vpcs": dict(name="VPCS", console_type="telnet", template_type="vpcs"),
    "nat": dict(name="Internet NAT", template_type="nat"),
}

# Plantilla de contingencia para NAT-OUT. El nodo `nat` integrado de GNS3 exige
# VMware (vmnet8) y no existe en este host; el respaldo es un nodo cloud atado
# a la interfaz de salida del host, que es además el diseño documentado
# (guia-topologia-gns3.md, ruling 5).
NAT_CLOUD_TEMPLATE = dict(name="SierraNet NAT-OUT (cloud)", template_type="cloud",
                          symbol=":/symbols/computer.svg")

NODES = ([("PFSENSE", "pfsense")] +
         [(f"ISP-{c}", "alpine-isp") for c in "ABC"] +
         [("SW-CORE", "alpine-switch"),
          ("SRV-SERVICIOS", "ubuntu"), ("SRV-NMS", "ubuntu")] +
         [(f"C-R{n:02d}", "vpcs") for n in range(1, 11)] +
         [("C-N01", "alpine-client"), ("C-N02", "alpine-client"),
          ("NAT-OUT", "nat")])

# Coordenadas del lienzo (guia-topologia-gns3.md §4).
NODE_POS = {
    "NAT-OUT": (0, -600),
    "ISP-A": (-300, -400), "ISP-B": (-100, -400), "ISP-C": (100, -400),
    "PFSENSE": (0, -200),
    "SW-CORE": (0, 0),
    "SRV-SERVICIOS": (-300, 200), "SRV-NMS": (-150, 200),
    **{f"C-R{n:02d}": (200 + 140 * ((n - 1) % 5), 200 + 120 * ((n - 1) // 5))
       for n in range(1, 11)},
    "C-N01": (200, 440), "C-N02": (340, 440),
}

# (extremo A, adaptador A, extremo B, adaptador B). El adaptador del switch es
# el índice de puerto 0-based del ruling de 16 adaptadores:
#   0 = troncal pfSense · 1-10 = C-R01..C-R10 · 11-12 = C-N01/C-N02
#   13 = SRV-SERVICIOS · 14 = SRV-NMS · 15 = libre
# El adaptador de NAT-OUT es simbólico: se resuelve al primer puerto libre del
# nodo (nodo nat o cloud), porque su numeración depende del tipo resuelto.
LINKS = ([("ISP-A", 1, "NAT-OUT", 0), ("ISP-B", 1, "NAT-OUT", 0),
          ("ISP-C", 1, "NAT-OUT", 0)] +
         [("PFSENSE", 2, "ISP-A", 0), ("PFSENSE", 3, "ISP-B", 0),
          ("PFSENSE", 4, "ISP-C", 0), ("PFSENSE", 1, "SW-CORE", 0)] +
         [(f"C-R{n:02d}", 0, "SW-CORE", n) for n in range(1, 11)] +
         [("C-N01", 0, "SW-CORE", 11), ("C-N02", 0, "SW-CORE", 12),
          ("SRV-SERVICIOS", 0, "SW-CORE", 13), ("SRV-NMS", 0, "SW-CORE", 14)])
