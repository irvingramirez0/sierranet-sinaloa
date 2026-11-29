# dedupe_vpcs.ps1 — RETIRADO
#
# Este script partia de una premisa FALSA: que los dos procesos vpcs.exe por
# nodo de GNS3 son "zombis" y hay que eliminar uno.
#
# LO QUE SE MIDIO EL 2026-11-28
#   GNS3 2.2.61 lanza dos vpcs.exe por nodo, pero NO sobran: se reparten los
#   dos sockets del nodo.
#
#     PID A  -> UDP 0.0.0.0:<-s>   (enlace con ubridge; por aqui viaja el trafico)
#     PID B  -> TCP 127.0.0.1:<p>  (consola telnet del nodo)
#
#   Al ejecutar la version anterior (que mataba al "mas reciente") el nodo
#   seguia apareciendo `started` en GNS3 pero el ping caia a 100% de perdida.
#   Rearrancar el nodo devolvia los 20 procesos y el ping volvia a 0%.
#
# CONCLUSION
#   20 procesos para 10 nodos es el estado CORRECTO. No hay nada que deduplicar.
#
# QUE USAR EN SU LUGAR
#   pwsh -File scripts\vpcs_diag.ps1            # informe: quien tiene cada socket
#   pwsh -File scripts\vpcs_diag.ps1 -Limpiar   # solo mata procesos SIN socket (huerfanos)
#
# Y para el problema real del ping (bridge de pfSense vacio):
#   php -f /mnt/cd/check_bridges.php   (desde el Shell de pfSense)

Write-Output 'dedupe_vpcs.ps1 esta RETIRADO: los 2 procesos por nodo son normales.'
Write-Output 'Usa en su lugar:  pwsh -File scripts\vpcs_diag.ps1'
Write-Output 'Para el ping, revisa los bridges:  php -f /mnt/cd/check_bridges.php  (en pfSense)'
exit 0
