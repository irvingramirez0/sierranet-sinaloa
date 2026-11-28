# Diagnostico: identifica cual de los dos procesos vpcs.exe por nodo posee
# el socket UDP -s (el que realmente recibe trafico).
$ErrorActionPreference = "SilentlyContinue"

$netstat = netstat -ano -p UDP
$holder = @{}
foreach ($line in $netstat) {
    if ($line -match '^\s*UDP\s+0\.0\.0\.0:(\d+)\s+\*:\*\s+(\d+)\s*$') {
        $holder[[int]$Matches[1]] = [int]$Matches[2]
    }
}

Write-Output "=== Procesos vpcs.exe por nodo ==="
Get-CimInstance Win32_Process -Filter "Name='vpcs.exe'" | ForEach-Object {
    $cmd = $_.CommandLine
    if ($cmd -match '-m\s+(\d+)\s+-i\s+\d+\s+-F\s+-s\s+(\d+)\s+-c\s+(\d+)') {
        $mod = [int]$Matches[1]; $sport = [int]$Matches[2]; $cport = [int]$Matches[3]
        $owner = $holder[$sport]
        $esDueno = ($owner -eq $_.ProcessId)
        $marca = if ($esDueno) { "DUENO" } else { "huerfano" }
        Write-Output ("  C-R{0:D2}  pid={1,-6} s={2} c={3}  {4}" -f ($mod+1), $_.ProcessId, $sport, $cport, $marca)
    }
}

# Resumen
$porMod = @{}
Get-CimInstance Win32_Process -Filter "Name='vpcs.exe'" | ForEach-Object {
    if ($_.CommandLine -match '-m\s+(\d+)') {
        $m = [int]$Matches[1]
        if (-not $porMod.ContainsKey($m)) { $porMod[$m] = 0 }
        $porMod[$m]++
    }
}
Write-Output ""
Write-Output ("Nodos con 2 procesos: " + (($porMod.GetEnumerator() | Where-Object { $_.Value -gt 1 }).Count))
