"""Conexión con las tarjetas: descubrimiento en tiempo de ejecución, filtro por rol, token firmado en cada solicitud."""
import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import timedelta

import httpx
from langchain_mcp_adapters.client import MultiServerMCPClient

from robotin import bitacora, config

TIEMPO_ESPERA = 10


class FirmaToken(httpx.Auth):
    """Agrega Authorization con un token recién firmado a CADA solicitud (así nunca se vence a mitad de la sesión)."""
    def __init__(self, sesion):
        self.sesion = sesion

    def auth_flow(self, request):
        request.headers["Authorization"] = f"Bearer {self.sesion.token()}"
        yield request


@dataclass
class Tarjeta:
    clave: str
    etiqueta: str
    url: str
    estado: str = "caída"            # "en línea" | "caída"
    error: str = ""
    herramientas: list = field(default_factory=list)   # BaseTool de LangChain, ya filtradas por rol
    descartadas: list = field(default_factory=list)    # el servidor las ofrece pero el rol no las recibe
    recursos: list = field(default_factory=list)       # {uri, nombre, descripcion}
    plantillas: list = field(default_factory=list)     # {uri, nombre, descripcion, parametros}
    prompts: list = field(default_factory=list)        # {nombre, descripcion, argumentos}

    @property
    def en_linea(self):
        return self.estado == "en línea"


def _mensaje(e: BaseException) -> str:
    if isinstance(e, BaseExceptionGroup):
        return "; ".join(_mensaje(x) for x in e.exceptions)[:200]
    return (str(e) or type(e).__name__)[:200]


def _conexion(sesion, url):
    return {"transport": "streamable_http", "url": url, "auth": FirmaToken(sesion), "timeout": timedelta(seconds=TIEMPO_ESPERA)}


def crear_cliente(sesion, servidores, claves):
    return MultiServerMCPClient({k: _conexion(sesion, servidores[k]["url"]) for k in claves})


async def _opcional(corrutina, campo):
    from mcp.shared.exceptions import McpError
    try:
        return getattr(await corrutina, campo)
    except McpError:
        return []


async def _descubrir_una(cliente, t: Tarjeta, permitidas):
    try:
        async with asyncio.timeout(TIEMPO_ESPERA + 5):
            herr = await cliente.get_tools(server_name=t.clave)
            async with cliente.session(t.clave) as s:
                # un servidor puede no ofrecer resources o prompts para este rol («Method not found»): eso no es una caída
                recursos = await _opcional(s.list_resources(), "resources")
                plantillas = await _opcional(s.list_resource_templates(), "resourceTemplates")
                prompts = await _opcional(s.list_prompts(), "prompts")
    except BaseException as e:                       # tarjeta caída o sin red: las demás siguen funcionando
        if isinstance(e, (KeyboardInterrupt, SystemExit)):
            raise
        t.estado, t.error = "caída", _mensaje(e)
        return
    t.herramientas = [h for h in herr if permitidas == "*" or h.name in permitidas]
    t.descartadas = [h.name for h in herr if h not in t.herramientas]
    t.recursos = [{"uri": str(r.uri), "nombre": r.name, "descripcion": r.description or ""} for r in recursos]
    t.plantillas = [{"uri": p.uriTemplate, "nombre": p.name, "descripcion": p.description or "",
                     "parametros": [x[1:-1] for x in _llaves(p.uriTemplate)]} for p in plantillas]
    t.prompts = [{"nombre": p.name, "descripcion": p.description or "",
                  "argumentos": [{"nombre": a.name, "requerido": bool(a.required)} for a in (p.arguments or [])]} for p in prompts]
    t.estado, t.error = "en línea", ""


def _llaves(plantilla):
    import re
    return re.findall(r"\{[^}]+\}", plantilla)


async def descubrir(sesion):
    """Por cada tarjeta del rol: tools/list, resources/list (y plantillas) y prompts/list, en tiempo de ejecución."""
    servidores, permitidas = config.servidores(), config.tarjetas_del_rol(sesion.rol)
    claves = [k for k in permitidas if k in servidores]
    cliente = crear_cliente(sesion, servidores, claves)
    tarjetas = {k: Tarjeta(k, servidores[k]["etiqueta"], servidores[k]["url"]) for k in claves}
    await asyncio.gather(*[_descubrir_una(cliente, tarjetas[k], permitidas[k]) for k in claves])
    # Si dos tarjetas tienen herramientas con el mismo nombre, se distinguen con el prefijo de la tarjeta.
    vistos: dict[str, list[Tarjeta]] = {}
    for t in tarjetas.values():
        for h in t.herramientas:
            vistos.setdefault(h.name, []).append(t)
    for nombre, lista in vistos.items():
        if len(lista) > 1:
            for t in lista:
                t.herramientas = [h.model_copy(update={"name": f"{t.clave}_{h.name}"}) if h.name == nombre else h for h in t.herramientas]
    for t in tarjetas.values():
        bitacora.registrar("tarjeta", usuario=sesion.usuario, tarjeta=t.clave, estado=t.estado, error=t.error,
                           herramientas=[h.name for h in t.herramientas], descartadas=t.descartadas)
    return cliente, tarjetas


async def leer_recurso(cliente, tarjeta, uri):
    t0 = time.perf_counter()
    blobs = await cliente.get_resources(tarjeta, uris=uri)
    texto = "\n".join(b.as_string() for b in blobs)
    return texto, {"tipo": "recurso", "tarjeta": tarjeta, "nombre": uri, "argumentos": {}, "resultado": texto[:500],
                   "segundos": round(time.perf_counter() - t0, 2), "error": False}


async def obtener_prompt(cliente, tarjeta, nombre, argumentos):
    """Devuelve los mensajes que entrega el servidor para enviarlos al agente."""
    t0 = time.perf_counter()
    mensajes = await cliente.get_prompt(tarjeta, nombre, arguments=argumentos)
    return mensajes, {"tipo": "prompt", "tarjeta": tarjeta, "nombre": nombre, "argumentos": argumentos,
                      "resultado": json.dumps([m.content for m in mensajes], ensure_ascii=False)[:500],
                      "segundos": round(time.perf_counter() - t0, 2), "error": False}
