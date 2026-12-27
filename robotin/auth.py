"""Inicio de sesión: contraseñas con bcrypt, leídas con el usuario robotin_auth (único acceso directo a la base)."""
import os
import time
from dataclasses import dataclass

import bcrypt
import psycopg

from robotin import bitacora
from robotin.token import firmar

_FALSO = bcrypt.hashpw(b"x", bcrypt.gensalt(6))   # para tardar igual cuando el usuario no existe
_intentos: dict[str, list[float]] = {}
MAX_INTENTOS, VENTANA_S = 5, 300


@dataclass(frozen=True)
class Sesion:
    usuario_id: int
    usuario: str
    rol: str
    cliente_id: int | None = None
    sucursal_id: int | None = None

    def token(self, minutos=3):
        """Token firmado de la sesión. Lo agrega Robotín a cada solicitud; el modelo nunca lo ve."""
        return firmar(self.usuario_id, self.rol, self.cliente_id, self.sucursal_id, minutos)


def _txt(x):
    return x.decode() if isinstance(x, (bytes, bytearray)) else x


def verificar_clave(clave: str, hash_guardado: str | bytes | None) -> bool:
    h = _txt(hash_guardado).encode() if hash_guardado else _FALSO
    ok = bcrypt.checkpw(clave.encode(), h)
    return ok and hash_guardado is not None


def _conexion():
    return psycopg.connect(host=os.environ.get("AUTH_DB_HOST", "localhost"), port=os.environ.get("AUTH_DB_PORT", "5433"),
                           dbname=os.environ.get("AUTH_DB_NAME", "farmacia"), user="robotin_auth",
                           password=os.environ["AUTH_PW"], connect_timeout=5)


def autenticar(usuario: str, clave: str) -> Sesion | None:
    ahora = time.time()
    recientes = [t for t in _intentos.get(usuario, []) if ahora - t < VENTANA_S]
    if len(recientes) >= MAX_INTENTOS:
        bitacora.registrar("login_bloqueado", usuario=usuario)
        return None
    with _conexion() as c:
        fila = c.execute("SELECT usuario_id, hash_contrasena, rol, cliente_id, sucursal_id FROM farmacia.usuario_app WHERE usuario = %s",
                         (usuario,)).fetchone()
    if not verificar_clave(clave, fila[1] if fila else None):
        _intentos[usuario] = recientes + [ahora]
        bitacora.registrar("login_fallido", usuario=usuario)
        return None
    _intentos.pop(usuario, None)
    s = Sesion(fila[0], usuario, _txt(fila[2]), fila[3], fila[4])
    bitacora.registrar("login", usuario=usuario, rol=s.rol)
    return s
