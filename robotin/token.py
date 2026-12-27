"""Token de sesión (JWT HS256). El modelo de lenguaje nunca lo ve."""
import os
import time
import jwt

ROLES = {"cliente", "farmaceutico", "gerente"}


def firmar(usuario_id, rol, cliente_id=None, sucursal_id=None, minutos=5):
    datos = {"sub": str(usuario_id), "rol": rol, "cliente_id": cliente_id,
             "sucursal_id": sucursal_id, "exp": int(time.time()) + minutos * 60}
    return jwt.encode(datos, os.environ["JWT_SECRET"], algorithm="HS256")


def validar(token):
    """Devuelve los datos o lanza jwt.InvalidTokenError (responder 401)."""
    d = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"],
                   options={"require": ["exp", "sub", "rol"]})
    if d["rol"] not in ROLES:
        raise jwt.InvalidTokenError("rol desconocido")
    if d["rol"] == "cliente" and d.get("cliente_id") is None:
        raise jwt.InvalidTokenError("falta cliente_id")
    if d["rol"] == "farmaceutico" and d.get("sucursal_id") is None:
        raise jwt.InvalidTokenError("falta sucursal_id")
    return d
