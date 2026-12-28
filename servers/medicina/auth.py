"""Validación del token (JWT HS256) y del origen. Este servidor solo atiende farmacéutico y gerente."""
import json
import os

import jwt

ROLES_PERMITIDOS = {"farmaceutico", "gerente"}
ORIGENES_POR_DEFECTO = "http://localhost:6274"   # MCP Inspector


def origenes_permitidos():
    return {o.strip() for o in os.environ.get("ORIGENES_PERMITIDOS", ORIGENES_POR_DEFECTO).split(",") if o.strip()}


def validar(token: str) -> dict:
    secreto = os.environ.get("JWT_SECRET", "")
    if len(secreto) < 32:
        raise jwt.InvalidTokenError("JWT_SECRET no configurado (mínimo 32 caracteres)")
    d = jwt.decode(token, secreto, algorithms=["HS256"], options={"require": ["exp", "sub", "rol"]})
    if d["rol"] not in {"cliente", "farmaceutico", "gerente"}:
        raise jwt.InvalidTokenError("rol desconocido")
    return d


async def _responder(send, estado, mensaje, extra=()):
    cuerpo = json.dumps({"error": mensaje}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": estado,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(cuerpo)).encode()), *extra]})
    await send({"type": "http.response.body", "body": cuerpo})


class Autenticacion:
    """Middleware ASGI: 403 por origen no permitido, 401 sin token válido, 403 por rol sin acceso."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        cab = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        if scope["path"] == "/health":
            return await _responder(send, 200, "ok")
        origen = cab.get("origin")
        if origen and origen not in origenes_permitidos():
            return await _responder(send, 403, "Origen no permitido")
        auth = cab.get("authorization", "")
        if not auth.lower().startswith("bearer "):
            return await _responder(send, 401, "Falta el token (Authorization: Bearer ...)",
                                    [(b"www-authenticate", b"Bearer")])
        try:
            datos = validar(auth[7:].strip())
        except jwt.InvalidTokenError as e:
            return await _responder(send, 401, f"Token inválido: {e}", [(b"www-authenticate", b"Bearer")])
        if datos["rol"] not in ROLES_PERMITIDOS:
            return await _responder(send, 403, f"El rol '{datos['rol']}' no tiene acceso a la tarjeta de Medicina")
        scope.setdefault("state", {})["usuario"] = datos
        return await self.app(scope, receive, send)
