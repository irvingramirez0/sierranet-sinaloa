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
#   3. Arranca tanda A (pfSense + 3 ISP + NAT-OUT) y espera el boot.
#   4. Arranca tanda B (SW-CORE): sin el switch no hay VLANs.
#   5. Arranca SRV-NMS e inyecta el NIC de gestion (hostfwd 28080).
#   6. Espera Zabbix, arranca SRV-SERVICIOS y los 12 VPCS (tandas C, D y E).
#   7. Aplica las IPs a los 12 clientes y deja el diagnostico de VPCS.

set -u
REPO="D:/SierraNet-ISP"
PROJ="92661fd2-83c8-470e-beaf-480a60bf631b"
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

sep "3. Tanda A (pfSense + ISP-A/B/C + NAT-OUT)"
# tandas.py abre el proyecto y arranca los cinco nodos de la tanda A.
# El bucle de curl anterior olvidaba NAT-OUT y no esperaba al boot.
python "$REPO/scripts/tandas.py" --start A --wait 240 || echo "  AVISO: tanda A incompleta"

sep "3b. Tanda B (SW-CORE)"
# Sin el switch los 12 clientes quedan aislados: no hay VLANs.
python "$REPO/scripts/tandas.py" --start B --wait 30 || echo "  AVISO: tanda B fallo"

sep "4. SRV-NMS + NIC de gestion"
python "$REPO/scripts/tandas.py" --start-one SRV-NMS --wait 120 || echo "  AVISO: NMS no arranco"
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
if [ "$OK" = "0" ]; then
  echo "  AVISO: Zabbix no responde aun; revisa 'systemctl is-active mysqld' en la consola (5906)"
  echo "  El NOC arrancara igual, pero mostrara 'fuente: ping' y lo dira."
fi

sep "5b. NOC (lee de Zabbix, no hace ping)"
# El host no tiene ruta a 10.10.30.0/24: la fuente tiene que ser la API de
# Zabbix por el reenvio 28080. Si arrancas el NOC haciendo ping desde el host
# vera todo caido con el laboratorio sano.
if [ "$CHECK" = "0" ]; then
  pkill -f "configs/servidores/noc.py" 2>/dev/null || true
  nohup python "$REPO/configs/servidores/noc.py" >/tmp/noc.log 2>&1 &
  sleep 3
  if curl -s -m 5 "http://127.0.0.1:8081/api/status" >/dev/null 2>&1; then
    echo "  NOC en http://127.0.0.1:8081"
  else
    echo "  AVISO: el NOC no arranco; mira /tmp/noc.log"
  fi
fi

sep "6. Servidores y clientes (tandas C, D y E)"
# SRV-SERVICIOS usa la VLAN 40, que cuelga del switch: la tanda B ya arranco.
python "$REPO/scripts/tandas.py" --start-one SRV-SERVICIOS --wait 180 || \
  echo "  AVISO: SRV-SERVICIOS no arranco"

# Los VPCS arrancan despues de pfSense, del NMS y del switch para que los
# puertos de consola no esten tomados por los proxies del servidor GNS3.
# Sus consolas cuelgan de VLAN 10 y 20, no de servicios.
python "$REPO/scripts/tandas.py" --start D --wait 180 || echo "  AVISO: la tanda D no arranco completa"
python "$REPO/scripts/tandas.py" --start E --wait 60 || echo "  AVISO: tanda E fallo"

sep "6a. Direccionamiento de los 12 VPCS"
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
