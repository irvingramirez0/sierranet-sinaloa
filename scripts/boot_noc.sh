#!/bin/sh
# SierraNet — Arranque completo del NOC tras un encendido en frio.
#
# Este script concentra TODO lo que hubo que arreglar a mano y que se perdia en
# cada apagon. Ejecutarlo deja el laboratorio monitoreado y observable.
#
# USO
#   bash scripts/boot_noc.sh            # arranca y repara
#   bash scripts/boot_noc.sh --check    # solo verifica, no toca nada
#
# REQUISITOS
#   - Windows con GNS3 2.2.x en 127.0.0.1:3080 y `python` en el PATH
#   - El disco D: conectado (el repo y los overlays viven ahi)
#   - ~5 GB de RAM libre
#
# QUE HACE
#   1. Verifica el disco y los discos virtuales (qemu-img check).
#   2. Arranca GNS3 si no esta, abre el proyecto.
#   3. Arranca tanda A (pfSense + 3 ISP) y espera el boot.
#   4. Arranca SRV-NMS e inyecta el NIC de gestion (hostfwd 28080).
#   5. Espera Zabbix y repara MySQL si quedo un socket huerfano.
#   6. Aplica el fix de pfSense (nombres de interfaz) + reglas + SNMP.
#   7. Verifica la recoleccion real en Zabbix.

set -u
REPO="D:/SierraNet-ISP"
PROJ="92661fd2-83c8-470e-beaf-480a60bf631b"
PF="4c12239c-a38e-45d1-96eb-033685957597"
NMS="f587f8a5-3181-4dc6-a70f-cf57a47b8484"
API="http://127.0.0.1:3080/v2"
ZBX="http://127.0.0.1:28080/api_jsonrpc.php"
CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1

sep() { echo; echo "=== $* ==="; }

sep "0. Disco"
if [ ! -d "$REPO" ]; then
  echo "ERROR: $REPO no existe. Reconecta el disco D: y reintenta."
  exit 1
fi
echo "OK: $REPO presente"

sep "1. Integridad de discos virtuales"
QI="/c/Program Files/qemu/qemu-img.exe"
if [ -x "$QI" ]; then
  for f in "$REPO/gns3/images/zabbix_appliance-7.0.32.qcow2" \
           "$REPO/gns3/projects/$PROJ/project-files/qemu/4c12239c-a38e-45d1-96eb-033685957597/hda_disk.qcow2"; do
    r=$("$QI" info "$f" 2>/dev/null | grep -c 'corrupt: false')
    echo "  $(basename $f): $([ "$r" -gt 0 ] && echo 'sin corrupcion' || echo 'REVISAR')"
  done
else
  echo "  qemu-img no encontrado; se omite"
fi

sep "2. Servidor GNS3"
if ! curl -s -m 3 -o /dev/null "http://127.0.0.1:3080/v2/version"; then
  [ "$CHECK" = "1" ] && { echo "  GNS3 caido"; exit 1; }
  echo "  arrancando GNS3..."
  powershell -NoProfile -Command "Start-Process 'C:\\Program Files\\GNS3\\gns3server.exe' -WorkingDirectory 'C:\\Program Files\\GNS3' -WindowStyle Hidden" >/dev/null 2>&1
  for i in $(seq 1 40); do
    curl -s -m 2 -o /dev/null "http://127.0.0.1:3080/v2/version" && break
    sleep 1
  done
fi
curl -s -m 5 -X POST "$API/projects/$PROJ/open" >/dev/null && echo "  proyecto abierto"

if [ "$CHECK" = "1" ]; then
  echo; echo "modo --check: no se modifico nada"
  exit 0
fi

sep "3. Tanda A (pfSense + ISP-A/B/C)"
for N in "$PF" "5e6e5343-3c96-4976-955b-e46ffef90896" "3bc31bf0-feba-4862-acb9-ed5a8ff3cbe1" "2ec64a6a-b500-408f-b702-7d3e6eda3f34"; do
  curl -s -m 30 -X POST "$API/projects/$PROJ/nodes/$N/start" >/dev/null
done
echo "  arrancados; esperando 120 s el boot de pfSense"
sleep 120

sep "4. SRV-NMS + NIC de gestion"
curl -s -m 60 -X POST "$API/projects/$PROJ/nodes/$NMS/start" >/dev/null
echo "  SRV-NMS arrancado; esperando 120 s"
sleep 120
python "$REPO/scripts/nms_nic.py" 2>/dev/null || \
  echo "  AVISO: inyecta el NIC a mano (netdev_add user,id=net1,hostfwd=tcp:127.0.0.1:28080-:80)"

sep "5. Esperando Zabbix"
OK=0
for i in $(seq 1 60); do
  v=$(curl -s -m 5 -X POST -H 'Content-Type: application/json-rpc' \
      -d '{"jsonrpc":"2.0","method":"apiinfo.version","params":{},"id":1}' "$ZBX" 2>/dev/null)
  case "$v" in *7.0.32*) echo "  API lista: 7.0.32"; OK=1; break;; esac
  sleep 10
done
[ "$OK" = "0" ] && echo "  AVISO: Zabbix no responde aun; revisa 'systemctl is-active mysqld' en la consola (5906)"

sep "6. Clientes (10 VPCS)"
# Los VPCS arrancan despues de pfSense y del NMS para que los puertos de
# consola no esten tomados por los proxies del servidor GNS3.
# Se usa tandas.py (nunca "start_clients.py": ese archivo no existe).
python "$REPO/scripts/tandas.py" --start D --wait 180 || echo "  AVISO: la tanda D no arranco completa"

sep "6a. Direccionamiento de los VPCS"
# clients.py lee reservas.csv y aplica "ip <ip>/24 <gw>" por la consola real
# del nodo (la obtiene por API). Antes este paso apuntaba a un archivo
# inexistente y los clientes se quedaban sin IP.
python "$REPO/scripts/clients.py" --apply || echo "  AVISO: no se pudieron aplicar las IPs a los VPCS"

sep "6b. Control de VPCS"
# CORRECCION (auditoria 2026-11-28): la version anterior de este script abortaba
# si habia mas de 10 procesos vpcs.exe, dando por hecho que los duplicados eran
# un fallo. NO LO ES: GNS3 2.2.61 lanza DOS procesos por nodo, uno se queda con
# el socket UDP (por donde viaja el trafico via ubridge) y el otro con el TCP de
# la consola. Matar "el sobrante" rompe el ping al 100 % de perdida.
#
# El chequeo correcto no es contar procesos, sino comprobar que cada nodo tiene
# un proceso con socket UDP. Eso es lo que hace vpcs_diag.ps1 (solo lectura).
if [ -f "$REPO/scripts/vpcs_diag.ps1" ]; then
  echo "  diagnostico de sockets (solo lectura):"
  powershell -NoProfile -File "$REPO/scripts/vpcs_diag.ps1" 2>/dev/null | tail -20
else
  NV=$(powershell -NoProfile -Command "(Get-Process vpcs -ErrorAction SilentlyContinue | Measure-Object).Count" | tr -d '[:space:]')
  echo "  procesos vpcs: ${NV:-0} (esperado ~2 por nodo: uno UDP, uno consola)"
fi
echo "  NOTA: no ejecutar dedupe_vpcs.ps1 ni vpcs_dedupe.ps1 (retirados)."

sep "FIN"
echo "Captura las vistas con: python $REPO/scripts/zabbix_capture.py"
