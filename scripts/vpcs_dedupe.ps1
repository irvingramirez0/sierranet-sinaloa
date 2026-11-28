# Elimina los procesos vpcs.exe duplicados que no poseen el socket UDP.
$ErrorActionPreference = "SilentlyContinue"

# 1) Mapa puerto-UDP -> PID que lo posee
$netstat = netstat -ano -p UDP
$holder = @{}
foreach ($line in $netstat) {
    if ($line -match '^\s*UDP\s+0\.0\.0\.0:(\d+)\s+\*:\*\s+(\d+)\s*$') {
        $holder[[int]$Matches[1]] = [int]$Matches[2]
    }
}
Write-Output "Sockets UDP en 101xx: $($holder.Count)"

# 2) Procesos vpcs con su puerto -s
$procs = @()
Get-CimInstance Win32_Process -Filter "Name='vpcs.exe'" | ForEach-Object {
    $cmd = $_.CommandLine
    if ($cmd -match '-s\s+(\d+)') {
        $procs += [pscustomobject]@{ Pid = $_.ProcessId; Sport = [int]$Matches[1] }
    }
}
Write-Output "Procesos vpcs: $($procs.Count)"

# 3) Para cada puerto, conservar al dueno y matar al resto
$porPuerto = $procs | Group-Object Sport
$kill = @()
foreach ($g in $porPuerto) {
    $sport = [int]$g.Name
    $owner = $holder[$sport]
    foreach ($p in $g.Group) {
        if ($p.Pid -ne $owner) { $kill += $p.Pid }
    }
    Write-Output ("puerto {0}: dueno={1} grupo={2}" -f $sport, $owner, ($g.Group.Pid -join ','))
}

if ($kill.Count -gt 0) {
    Write-Output "Eliminando $($kill.Count) duplicados: $($kill -join ',')"
    foreach ($id in $kill) {
        Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    }
} else {
    Write-Output "No hay duplicados que eliminar"
}

Start-Sleep -Seconds 2
$rest = @(Get-Process vpcs -ErrorAction SilentlyContinue)
Write-Output "vpcs.exe restantes: $($rest.Count)"
