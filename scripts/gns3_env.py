"""Cliente mínimo de la API de gns3server para el proyecto SierraNet."""
import json, subprocess, time, urllib.error, urllib.request

BASE = "http://127.0.0.1:3080/v2"
SERVER = r"C:\Program Files\GNS3\gns3server.exe"

def api(method, path, **payload):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
        return json.loads(body) if body else {}

def start_server():
    try:
        api("GET", "/version")
    except Exception:
        subprocess.Popen([SERVER, "--host", "127.0.0.1", "--port", "3080", "--local"],
                         creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(60):
        try:
            version = api("GET", "/version")
            if api("GET", "/computes/local").get("connected"):
                return version
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError("gns3server o el cómputo local no estuvo listo en 120 s")

def stop_server():
    try:
        api("POST", "/shutdown")
    except urllib.error.HTTPError:
        # 404/403: this running server was not started with --local, so the
        # API cannot stop it; fall back to terminating the process.
        subprocess.run(["taskkill", "/IM", "gns3server.exe", "/F"],
                       capture_output=True)
