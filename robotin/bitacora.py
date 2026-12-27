"""Bitácora: una línea JSON por evento, con fecha y hora. Si no se puede escribir, la aplicación sigue funcionando."""
import json
import os
import sys
from datetime import datetime


def registrar(evento, **datos):
    linea = {"fecha": datetime.now().isoformat(timespec="seconds"), "evento": evento, **datos}
    ruta = os.environ.get("BITACORA", "bitacora.log")
    try:
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(linea, ensure_ascii=False, default=str) + "\n")
    except OSError as e:                       # disco lleno, sin permisos, ruta inválida: no debe tumbar a Robotín
        print(f"[bitacora] no se pudo escribir en {ruta}: {e}", file=sys.stderr)
