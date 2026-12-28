"""Tarjeta de Citas · servidor MCP (Streamable HTTP, sin estado) · puerto 8005.

Cada rol recibe SOLO sus capacidades (tools, resources y prompts), porque el servidor entrega una aplicación MCP distinta
según el rol del token. El cliente que agenda es siempre el del token: la herramienta del rol cliente ni siquiera tiene
el parámetro cliente_id.

Ejecutar desde la raíz del repositorio:   python -m servers.citas.servidor
"""
import contextlib
import functools
import json
import os
from contextvars import ContextVar
from typing import Annotated

import jwt
from pydantic import Field

try:                                               # SDK de MCP 2.x
    from mcp.server.mcpserver import MCPServer as _Servidor
    from mcp.server.mcpserver.exceptions import ToolError
    _V2 = True
except ImportError:                                # SDK de MCP 1.x
    from mcp.server.fastmcp import FastMCP as _Servidor
    from mcp.server.fastmcp.exceptions import ToolError
    _V2 = False
from mcp.server.transport_security import TransportSecuritySettings

from . import reglas as r
from .calendario import ErrorCalendario, desde_entorno
from .db import BaseCitas
from .servicio import ServicioCitas

PUERTO = int(os.environ.get("PUERTO", "8005"))
ROLES = ("cliente", "farmaceutico", "gerente")
USUARIO: ContextVar = ContextVar("usuario")

Servicio = Annotated[str, Field(description="Nombre del servicio: Vacunación, Toma de presión, Prueba de glucosa o Asesoría farmacéutica.")]
Sucursal = Annotated[str, Field(description="Sucursal: Zona 1, Zona 10, Quetzaltenango o Escuintla.")]
Fecha = Annotated[str, Field(description="Fecha en formato AAAA-MM-DD, por ejemplo 2027-01-04.")]
Inicio = Annotated[str, Field(description="Fecha y hora de inicio AAAA-MM-DDTHH:MM, hora de Guatemala, por ejemplo 2027-01-04T09:00. Debe ser uno de los espacios libres de consultar_disponibilidad.")]
CitaId = Annotated[int, Field(description="Número de la cita.")]


def _envolver(fn):
    @functools.wraps(fn)
    async def f(*a, **k):
        import asyncio
        import psycopg
        try:
            return await asyncio.to_thread(functools.partial(fn, *a, **k))
        except r.EntradaInvalida as e:
            raise ToolError(str(e)) from None
        except ErrorCalendario as e:
            raise ToolError(f"Google Calendar no está disponible: {e}") from None
        except psycopg.Error:
            raise ToolError("La base de datos de Citas no respondió; intente de nuevo en un momento.") from None
    return f


def _u():
    return USUARIO.get()


def crear_servidor(sv: ServicioCitas, rol: str):
    mcp = _Servidor("citas", instructions=(
        "Citas de servicios de la farmacia (vacunación, toma de presión, glucosa, asesoría). Para agendar: "
        "consultar_disponibilidad y luego agendar_cita con uno de los espacios libres. Agendar y cancelar modifican datos "
        "y requieren la confirmación del usuario."))

    @mcp.tool(description="Servicios disponibles con su duración y las sucursales (y horarios) donde se ofrecen.")
    @_envolver
    def listar_servicios():
        return sv.listar_servicios(_u())

    @mcp.tool(description="Espacios libres del día para un servicio en una sucursal, según el horario de atención y los eventos del calendario de la sucursal.")
    @_envolver
    def consultar_disponibilidad(servicio: Servicio, sucursal: Sucursal, fecha: Fecha):
        return sv.consultar_disponibilidad(_u(), servicio, sucursal, fecha)

    if rol == "cliente":
        @mcp.tool(description="MODIFICA DATOS (pide confirmación). Verifica de nuevo la disponibilidad, guarda la cita en PostgreSQL y crea el evento en Google Calendar en una misma transacción. La cita es siempre del cliente que inició sesión. Devuelve el número de cita.")
        @_envolver
        def agendar_cita(servicio: Servicio, sucursal: Sucursal, inicio: Inicio):
            return sv.agendar_cita(_u(), servicio, sucursal, inicio)

        @mcp.tool(description="Citas futuras del cliente que inició sesión, leídas de PostgreSQL.")
        @_envolver
        def mis_citas():
            return sv.mis_citas(_u())

    if rol == "farmaceutico":
        @mcp.tool(description="MODIFICA DATOS (pide confirmación). Agenda una cita para un cliente en la sucursal del farmacéutico: verifica la disponibilidad, guarda en PostgreSQL y crea el evento en Google Calendar en una misma transacción. Devuelve el número de cita.")
        @_envolver
        def agendar_cita(servicio: Servicio, sucursal: Sucursal, inicio: Inicio,
                         cliente_id: Annotated[int, Field(description="Número de cliente para quien se agenda.")]):
            return sv.agendar_cita(_u(), servicio, sucursal, inicio, cliente_id)

    if rol in ("cliente", "farmaceutico"):
        @mcp.tool(description="MODIFICA DATOS (pide confirmación). Cancela una cita (propia del cliente, o de la sucursal del farmacéutico) si está dentro del plazo de la política: marca la fila como cancelada y borra el evento de Google Calendar.")
        @_envolver
        def cancelar_cita(cita_id: CitaId):
            return sv.cancelar_cita(_u(), cita_id)

    if rol in ("farmaceutico", "gerente"):
        @mcp.tool(description="Citas del día en una sucursal, con servicio, cliente, estado y asistencia. El farmacéutico solo ve su sucursal; el gerente, todas (solo lectura).")
        @_envolver
        def agenda_sucursal(sucursal: Sucursal, fecha: Fecha):
            return sv.agenda_sucursal(_u(), sucursal, fecha)

    if rol == "farmaceutico":
        @mcp.tool(description="MODIFICA DATOS (pide confirmación). Marca si el cliente asistió a la cita (en la base y en el evento del calendario). Solo para citas ya ocurridas de su sucursal.")
        @_envolver
        def registrar_asistencia(cita_id: CitaId, asistio: Annotated[bool, Field(description="Verdadero si asistió.")]):
            return sv.registrar_asistencia(_u(), cita_id, asistio)

    # ------------------------------------------------------------ resources
    @mcp.resource("citas://servicios", name="servicios", mime_type="application/json",
                  description="Catálogo de servicios, duración, sucursales y horarios de atención.")
    def servicios() -> str:
        return json.dumps(sv.listar_servicios(_u()), ensure_ascii=False, indent=2)

    @mcp.resource("citas://politica-cancelacion", name="politica_cancelacion", mime_type="text/plain",
                  description="Plazo y condiciones para cancelar o reprogramar.")
    def politica() -> str:
        return r.POLITICA

    if rol in ("farmaceutico", "gerente"):
        @mcp.resource("citas://agenda/{sucursal}/{fecha}", name="agenda", mime_type="application/json",
                      description="Agenda de una sucursal en una fecha. Sucursal sin espacios: zona1, zona10, quetzaltenango, escuintla (o su número 1 a 4).")
        def agenda(sucursal: str, fecha: str) -> str:
            try:
                return json.dumps(sv.agenda_sucursal(_u(), sucursal, fecha), ensure_ascii=False, indent=2)
            except r.EntradaInvalida as e:
                raise ValueError(str(e)) from None

    # --------------------------------------------------------------- prompts
    if rol in ("cliente", "farmaceutico"):
        @mcp.prompt(description="Pide los datos que faltan, consulta disponibilidad, propone horarios y confirma antes de agendar.")
        def agendar_guiado(servicio: str) -> str:
            quien = "el cliente" if rol == "cliente" else "el cliente indicado por el farmacéutico (pida su número)"
            return (f"Ayude a agendar una cita de «{servicio}» para {quien}.\n"
                    "1. Pregunte lo que falte: sucursal y fecha preferidas.\n"
                    "2. Llame a consultar_disponibilidad y proponga 3 o 4 horarios libres.\n"
                    "3. Cuando elija uno, repita servicio, sucursal, fecha y hora y pida confirmación EXPRESA.\n"
                    "4. Solo con la confirmación llame a agendar_cita con uno de los horarios libres.\n"
                    "5. Informe el número de cita. No invente horarios ni número de cita.")

    if rol in ("farmaceutico", "gerente"):
        @mcp.prompt(description="Resume la agenda del día: citas, espacios libres y asistencia.")
        def resumen_agenda(sucursal: str, fecha: str) -> str:
            return (f"Resuma la agenda de {sucursal} del {fecha}.\n"
                    "1. Llame a agenda_sucursal.\n"
                    "2. Para cada servicio de listar_servicios, llame a consultar_disponibilidad y cuente los espacios libres.\n"
                    "3. Presente: citas agendadas y canceladas, asistencia (asistieron, no asistieron, sin registrar) y espacios libres.\n"
                    "4. No muestre datos que las herramientas no devolvieron.")

    return mcp


def _respuesta(estado, mensaje, extra=()):
    cuerpo = json.dumps({"error": mensaje}, ensure_ascii=False).encode()
    return [{"type": "http.response.start", "status": estado,
             "headers": [(b"content-type", b"application/json; charset=utf-8"),
                         (b"content-length", str(len(cuerpo)).encode()), *extra]},
            {"type": "http.response.body", "body": cuerpo}]


class Enrutador:
    """Valida origen y token (401/403) y envía la solicitud a la aplicación MCP del rol del token."""

    def __init__(self, apps):
        self.apps = apps

    async def _enviar(self, send, partes):
        for p in partes:
            await send(p)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            async with contextlib.AsyncExitStack() as pila:
                for a in self.apps.values():
                    await pila.enter_async_context(a.router.lifespan_context(a))
                while True:
                    m = await receive()
                    if m["type"] == "lifespan.startup":
                        await send({"type": "lifespan.startup.complete"})
                    elif m["type"] == "lifespan.shutdown":
                        await send({"type": "lifespan.shutdown.complete"})
                        return
        if scope["type"] != "http":
            return
        cab = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        if scope["path"] == "/health":
            return await self._enviar(send, _respuesta(200, "ok"))
        permitidos = {o.strip() for o in os.environ.get("ORIGENES_PERMITIDOS", "http://localhost:6274").split(",")}
        if cab.get("origin") and cab["origin"] not in permitidos:
            return await self._enviar(send, _respuesta(403, "Origen no permitido"))
        auth = cab.get("authorization", "")
        bearer = [(b"www-authenticate", b"Bearer")]
        if not auth.lower().startswith("bearer "):
            return await self._enviar(send, _respuesta(401, "Falta el token (Authorization: Bearer ...)", bearer))
        try:
            secreto = os.environ.get("JWT_SECRET", "")
            if len(secreto) < 32:
                raise jwt.InvalidTokenError("JWT_SECRET no configurado")
            d = jwt.decode(auth[7:].strip(), secreto, algorithms=["HS256"], options={"require": ["exp", "sub", "rol"]})
            if d["rol"] not in ROLES:
                raise jwt.InvalidTokenError("rol desconocido")
            if d["rol"] == "cliente" and d.get("cliente_id") is None:
                raise jwt.InvalidTokenError("falta cliente_id")
            if d["rol"] == "farmaceutico" and d.get("sucursal_id") is None:
                raise jwt.InvalidTokenError("falta sucursal_id")
        except jwt.InvalidTokenError as e:
            return await self._enviar(send, _respuesta(401, f"Token inválido: {e}", bearer))
        marca = USUARIO.set({"rol": d["rol"], "cliente_id": d.get("cliente_id"), "sucursal_id": d.get("sucursal_id"),
                             "sub": d["sub"]})
        try:
            await self.apps[d["rol"]](scope, receive, send)
        finally:
            USUARIO.reset(marca)


def crear_app(sv: ServicioCitas = None):
    if sv is None:
        sv = ServicioCitas(BaseCitas(), desde_entorno())
    seg = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    apps = {}
    for rol in ROLES:
        mcp = crear_servidor(sv, rol)
        if _V2:
            apps[rol] = mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=seg)
        else:
            mcp.settings.stateless_http, mcp.settings.json_response = True, True
            mcp.settings.transport_security = seg
            apps[rol] = mcp.streamable_http_app()
    return Enrutador(apps)


def main():
    import uvicorn
    uvicorn.run(crear_app(), host=os.environ.get("HOST", "0.0.0.0"), port=PUERTO)


if __name__ == "__main__":
    main()
