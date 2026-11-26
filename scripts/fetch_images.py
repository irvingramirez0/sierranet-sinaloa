"""Descarga las imágenes base del laboratorio con verificación de tamaño.

Uso:
    python scripts\\fetch_images.py            # descarga lo que falte
    python scripts\\fetch_images.py --check    # solo verifica las 4 imágenes

Las descargas grandes se hacen por partes en <archivo>.part y se reanudan
si el proceso se interrumpe. Si la fuente viene comprimida (.gz) se guarda
con su extensión real; el .iso se descomprime en un paso aparte.
"""
import hashlib, os, pathlib, sys, time, urllib.error, urllib.request

IMAGES = pathlib.Path(r"D:\SierraNet-ISP\gns3\images")
IMAGES.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "pfSense-CE-2.7.2-RELEASE-amd64.iso":
        "https://atxfiles.netgate.com/mirror/downloads/pfSense-CE-2.7.2-RELEASE-amd64.iso.gz",
    "ubuntu-24.04-server-cloudimg-amd64.img":
        "https://cloud-images.ubuntu.com/releases/24.04/release/ubuntu-24.04-server-cloudimg-amd64.img",
    # Sustitución aprobada por el controlador 2026-11-26: la URL del brief
    # (alpine-virt-3.21.3-x86_64.qcow2) responde 404 en dl-cdn; se usa el
    # variant cloudinit bios r0 de la misma línea 3.21.
    "alpine-3.21-virt.qcow2":
        "https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/cloud/generic_alpine-3.21.2-x86_64-bios-cloudinit-r0.qcow2",
    "alpine-3.21-cloudinit.qcow2":
        "https://dl-cdn.alpinelinux.org/alpine/v3.21/releases/cloud/generic_alpine-3.21.2-x86_64-bios-cloudinit-r0.qcow2",
}

USER_AGENT = "SierraNet-ISP/0.2 (+fetch_images.py)"
ATTEMPTS = 3


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_name(name, url):
    """Nombre en disco del artefacto descargado (conserva .gz si la URL lo trae)."""
    return name + ".gz" if url.endswith(".gz") else name


def human(nbytes):
    return f"{nbytes} bytes ({nbytes / 2**20:.1f} MiB)"


def fetch(url, dest):
    """Descarga url -> dest reanudando un .part previo. Devuelve bytes totales."""
    part = dest.with_name(dest.name + ".part")
    for attempt in range(1, ATTEMPTS + 1):
        offset = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        if offset:
            req.add_header("Range", f"bytes={offset}-")
            print(f"  reanudando en {human(offset)} (intento {attempt}/{ATTEMPTS})")
        else:
            print(f"  intento {attempt}/{ATTEMPTS}")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                if offset and r.status != 206:
                    print("  el servidor no soporta reanudación; se reinicia")
                    offset = 0
                    part.unlink(missing_ok=True)
                total = r.headers.get("Content-Length")
                total = int(total) + offset if total else None
                mode = "ab" if offset else "wb"
                done = offset
                last = 0.0
                with open(part, mode) as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        now = time.time()
                        if now - last >= 5:
                            last = now
                            pct = f"{100 * done / total:5.1f}%" if total else "  ?  "
                            print(f"    {pct}  {human(done)}", flush=True)
            got = part.stat().st_size
            if total is not None and got < total:
                raise IOError(f"descarga incompleta: {got}/{total} bytes")
            os.replace(part, dest)
            return got
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            print(f"  fallo: {exc}")
            if attempt == ATTEMPTS:
                raise
            time.sleep(3)
    raise RuntimeError("inalcanzable")


if "--check" in sys.argv:
    for name in SOURCES:
        p = IMAGES / name
        print(name, human(os.path.getsize(p)) if p.exists() else "FALTA")
    sys.exit(0)

for name, url in SOURCES.items():
    dest = IMAGES / name
    if dest.exists():
        print("ya existe:", name, human(os.path.getsize(dest)))
        continue
    target = IMAGES / download_name(name, url)
    if target.exists():
        print("ya descargado:", target.name, human(os.path.getsize(target)))
    else:
        print("descargando:", name, "<-", url)
        size = fetch(url, target)
        print("  listo:", human(size))
    print("  sha256:", sha256(target))
