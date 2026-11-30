"""Valida la sintaxis de un archivo PHP sin tener PHP instalado.

Usa el parser `phply` (PHP 5.x) para detectar errores de sintaxis antes de
llevar el script al laboratorio, donde no hay forma rapida de editar y
reintentar.

LIMITACION: phply implementa PHP 5. Un archivo que use sintaxis de PHP 7+
(zero-width, tipos en propiedades) puede dar falso positivo. Para este proyecto
los scripts son PHP 5 compatible, que es lo que corre pfSense 2.7.

USO
  python -I scripts\\php_lint.py configs\\pfsense\\pfsense-v2.xml (via pf_apply_config.py)
"""
from __future__ import annotations

import sys


def lint(path: str) -> int:
    try:
        from phply import phplex, phpparse
    except ImportError:
        print("falta phply: pip install phply", file=sys.stderr)
        return 2

    src = open(path, encoding="utf-8").read()
    lexer = phplex.lexer.clone()
    lexer.lineno = 1
    # phply no expone `parser`: el objeto se obtiene con make_parser().
    parser = phpparse.make_parser()
    try:
        parser.parse(src, lexer=lexer)
    except Exception as e:  # noqa: BLE001 - el parser lanza tipos variados
        print(f"ERROR DE SINTAXIS en {path}: {e}", file=sys.stderr)
        return 1
    print(f"SINTAXIS PHP: OK  ({path}, {len(src)} bytes)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("uso: python -I scripts\\php_lint.py <archivo.php>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(lint(sys.argv[1]))
