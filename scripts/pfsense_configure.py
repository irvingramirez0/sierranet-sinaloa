"""Configura pfSense vía API REST (v2) desde el host con acceso a 10.10.30.1.

Requiere: pfSense 2.7.2 con API habilitada y token/credenciales.
Uso:
  python scripts\\pfsense_configure.py --check
  python scripts\\pfsense_configure.py --vlans
  python scripts\\pfsense_configure.py --dhcp
"""
import argparse
import base64
import json
import ssl
import sys
import urllib.error
import urllib.request

BASE = "https://10.10.30.1/api/v2"
USER = "admin"
PASSWORD = "pfsense"   # contraseña por defecto de pfSense; cambiar tras primer login

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    auth = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Basic {auth}"},
        method=method)
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=30) as r:
            body = r.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return None


def check() -> int:
    r = api("GET", "/system/user")
    if r is None:
        print("API no responde (¿habilitada? ¿credenciales?)")
        return 1
    print("API OK")
    return 0


def describe_vlans() -> int:
    r = api("GET", "/interface/vlan")
    print(json.dumps(r, indent=1)[:800] if r else "sin datos")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--vlans", action="store_true")
    args = ap.parse_args()
    if args.check:
        return check()
    if args.vlans:
        return describe_vlans()
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
