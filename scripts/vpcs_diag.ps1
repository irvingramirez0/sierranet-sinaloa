# Diagnostico de los procesos vpcs de GNS3 (SOLO LECTURA por defecto).
#
# CONCLUSION MEDIDA EL 2026-11-28
#   Tener 20 procesos vpcs.exe para 10 nodos es NORMAL en GNS3 2.2.61 y
#   NECESARIO. Cada nodo usa DOS procesos con la misma linea de comandos:
#
#     PID A  -p 5008 -s 10042  -> UDP 0.0.0.0:10042  (enlace con ubridge)
#     PID B  -p 5008 -s 10042  -> TCP 127.0.0.1:5008 (consola telnet)
#
#   El proceso A transporta el trafico del cliente (por el llegan y vuelven
#   los paquetes). El proceso B es el que atiende la consola cuando se abre
#   desde GNS3.
#
#   COMPROBADO: matar el proceso B con dedupe_vpcs.ps1 deja el nodo marcado
#   `started` en GNS3 pero el ping pasa a 100% de perdida. Al rearrancar el
#   nodo, los 20 procesos vuelven y el ping regresa a 0%.
#
#   Por tanto: NO hay zombis. La averia historica de "2 procesos por nodo"
#   estaba mal diagnosticada. Lo que de verdad rompia el ping era el bridge
#   de pfSense sin miembros (ver check_bridges.php).
#
# Uso:
#   pwsh -File scripts\vpcs_diag.ps1          # informe de estado
#   pwsh -File scripts\vpcs_diag.ps1 -Limpiar # mata los que NO tienen socket activo
#
# -Limpiar solo elimina procesos huerfanos (sin UDP ni TCP), que aparecen
# cuando GNS3 cierra mal un nodo. Nunca elimina un proceso con socket.

param([switch]$Limpiar)

$ErrorActionPreference = 'SilentlyContinue'

if (-not (Get-Command netstat -ErrorAction SilentlyContinue)) {
    Write-Output 'netstat no disponible'; exit 1
}

# Puertos UDP y TCP que tiene abiertos cada PID.
$udp = @{}; $tcp = @{}
foreach ($l in (netstat -ano -p UDP)) {
    if ($l -match 'UDP\s+\S+:(\d+)\s+\S+\s+(\d+)\s*$') { $udp[[int]$matches[1]] = [int]$matches[2] }
}
foreach ($l in (netstat -ano -p TCP)) {
    if ($l -match 'TCP\s+\S+:(\d+)\s+\S+\s+\S+\s+(\d+)\s*$') { $tcp[[int]$matches[1]] = [int]$matches[2] }
}

$procs = Get-CimInstance Win32_Process -Filter "Name='vpcs.exe'" | ForEach-Object {
    $pl = $_.CommandLine
    [pscustomobject]@{
        PID    = $_.ProcessId
        Puerto = if ($pl -match '-p\s+(\d+)') { [int]$matches[1] } else { 0 }
        SPort  = if ($pl -match '-s\s+(\d+)') { [int]$matches[1] } else { 0 }
        TieneUdp = ($pl -match '-s\s+(\d+)') -and ($udp[[int]$matches[1]] -eq $_.ProcessId)
        TieneTcp = ($pl -match '-p\s+(\d+)') -and ($tcp[[int]$matches[1]] -eq $_.ProcessId)
    }
}

if (-not $procs) { Write-Output 'No hay procesos vpcs (laboratorio detenido).'; exit 0 }

$porNodo = $procs | Group-Object Puerto
Write-Output "Procesos vpcs: $($procs.Count) en $($porNodo.Count) nodos"
Write-Output ''
Write-Output ('{0,-8} {1,-7} {2,-8} {3,-6} {4,-6} {5}' -f 'NODO','PID','UDP','enlace','consola','estado')
foreach ($g in ($porNodo | Sort-Object Name)) {
    foreach ($p in $g.Group) {
        $estado = if ($p.TieneUdp -or $p.TieneTcp) { 'activo' } else { 'HUERFANO' }
        Write-Output ('{0,-8} {1,-7} {2,-8} {3,-6} {4,-6} {5}' -f $g.Name, $p.PID, $p.SPort,
            $(if ($p.TieneUdp) {'si'} else {'-'}),
            $(if ($p.TieneTcp) {'si'} else {'-'}), $estado)
    }
}

$huerfanos = $procs | Where-Object { -not $_.TieneUdp -and -not $_.TieneTcp }
Write-Output ''
Write-Output "Nodos con enlace UDP: $(($procs | Where-Object TieneUdp).Count) de $($porNodo.Count)"
Write-Output "Procesos huerfanos: $($huerfanos.Count)"

if ($huerfanos -and $Limpiar) {
    foreach ($p in $huerfanos) {
        try { Stop-Process -Id $p.PID -Force -ErrorAction Stop; Write-Output "  matado huerfano $($p.PID)" }
        catch { Write-Output "  fallo al matar $($p.PID): $($_.Exception.Message)" }
    }
} elseif ($huerfanos) {
    Write-Output 'Para limpiar los huerfanos: pwsh -File scripts\vpcs_diag.ps1 -Limpiar'
}

# Un nodo sin enlace UDP no puede transportar trafico.
$sinEnlace = $porNodo | Where-Object { -not ($_.Group | Where-Object TieneUdp) }
if ($sinEnlace) {
    Write-Output ''
    Write-Output "AVISO: nodos sin enlace UDP (el ping fallara): $($sinEnlace.Name -join ', ')"
    Write-Output 'Remedio: parar y arrancar el nodo de nuevo desde GNS3.'
}
