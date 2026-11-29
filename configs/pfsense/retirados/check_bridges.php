"""Verifica que los bridges de pfSense tengan miembros en el KERNEL.

POR QUE EXISTE ESTE SCRIPT
  `ifconfig bridge0` puede mostrar la IP correcta y aun asi no pasar ni un
  paquete: pfSense crea el bridge VACIO cuando los <members> del config.xml
  no son nombres de interfaz configurada. Lo hace sin error, sin log y sin
  aviso (ver /etc/inc/interfaces.inc, interface_bridge_configure:
  `if (empty($checklist[$member])) { continue; }`).

  Ese fallo silencioso costo horas de diagnostico: el ping fallaba, el ARP
  aprendia MACs (L2 bien) y todo parecia correcto en la configuracion.

QUE COMPRUEBA
  1. Que bridge0 y bridge1 existan.
  2. Que tengan el numero esperado de miembros unidos en el kernel.
  3. Que la interfaz logica del segmento tenga la IP correcta.

COMO SE USA
  Se ejecuta DESDE pfSense (Shell, opcion 8) despues del arranque:
      php -f /mnt/cd/check_bridges.php
  Devuelve 0 si todo esta bien, 1 si falta algun miembro.
"""

$ESPERADO = array(
    "bridge0" => array("miembros" => 10, "iface" => "opt12", "ip" => "10.10.10.1"),
    "bridge1" => array("miembros" => 2,  "iface" => "opt15", "ip" => "10.10.20.1"),
);

$fallos = 0;

foreach ($ESPERADO as $dev => $esp) {
    $salida = array();
    exec("/sbin/ifconfig " . escapeshellarg($dev) . " 2>&1", $salida);
    $texto = implode("\n", $salida);

    if (strpos($texto, "does not exist") !== false || empty($salida)) {
        echo "FALLO  $dev no existe (pfSense no lo creo)\n";
        $fallos++;
        continue;
    }

    $n = preg_match_all('/^\s+member:/m', $texto, $m);
    if ($n === $esp["miembros"]) {
        echo "OK     $dev con $n miembros unidos\n";
    } else {
        echo "FALLO  $dev tiene $n miembros, se esperaban {$esp['miembros']}\n";
        echo "       -> ejecutar: php -f /mnt/cd/bridge3.php && /etc/rc.reload_all\n";
        $fallos++;
    }

    if (strpos($texto, $esp["ip"]) === false) {
        echo "FALLO  $dev no tiene la IP {$esp['ip']}\n";
        $fallos++;
    }
}

echo "\n";
if ($fallos === 0) {
    echo "=== BRIDGES OK ===\n";
} else {
    echo "=== $fallos FALLOS ===\n";
}
exit($fallos === 0 ? 0 : 1);
