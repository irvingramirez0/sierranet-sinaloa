"""Captura las vistas del NOC Zabbix con Chrome headless.

Requisitos: Chrome instalado y `pip install playwright`. Se usa channel="chrome"
para no descargar un navegador propio (el laboratorio no tiene salida a Internet
desde la VM, pero el host si).

Uso:
  python scripts/zabbix_capture.py
  python scripts/zabbix_capture.py --url http://127.0.0.1:28080 --user Admin --password zabbix
"""
import argparse
import pathlib
import sys
import time

VIEWS = {
    "zbx-vista1-estado.png":     "/zabbix.php?action=problem.view",
    "zbx-vista2-topologia.png":  "/zabbix.php?action=map.view",
    "zbx-vista3-dashboards.png": "/zabbix.php?action=dashboard.view",
    "zbx-hosts.png":             "/zabbix.php?action=host.view",
    "zbx-sla.png":               "/zabbix.php?action=sla.list",
    "zbx-triggers.png":          "/zabbix.php?action=triggers.view",
    "zbx-latest-data.png":       "/zabbix.php?action=latest.view",
    "zbx-actions.png":           "/zabbix.php?action=action.list",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:28080")
    ap.add_argument("--user", default="Admin")
    ap.add_argument("--password", default="zabbix")
    ap.add_argument("--out", default=r"D:\SierraNet-ISP\Evidencias\zabbix")
    a = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Falta playwright: pip install playwright")
        return 2

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True)
        pg = b.new_page(viewport={"width": 1600, "height": 900})
        pg.goto(f"{a.url}/index.php", wait_until="networkidle", timeout=60000)
        pg.fill('input[name="name"]', a.user)
        pg.fill('input[name="password"]', a.password)
        pg.click('button[type="submit"]')
        pg.wait_for_url("**/zabbix.php**", timeout=60000)
        print("autenticado en", a.url)
        for fn, path in VIEWS.items():
            try:
                pg.goto(a.url + path, wait_until="networkidle", timeout=45000)
                time.sleep(3)
                pg.screenshot(path=str(out / fn))
                print("  OK", fn)
            except Exception as e:
                print("  ERR", fn, str(e)[:70])
        b.close()
    print(f"capturas en {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
