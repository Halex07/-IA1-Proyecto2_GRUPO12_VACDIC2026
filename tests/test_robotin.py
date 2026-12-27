"""Pruebas de Robotín con servidores MCP reales (en proceso, con validación de token) y un modelo simulado."""
import asyncio
import os
import socket
import tempfile
import threading

import jwt
import pytest
import uvicorn
import yaml
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from mcp.server.fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import PlainTextResponse

from robotin import agente, auth, mcp_cliente
from robotin.auth import Sesion

SECRETO = "t" * 40
os.environ["JWT_SECRET"] = SECRETO
os.environ["BITACORA"] = os.path.join(tempfile.gettempdir(), "bitacora_prueba.log")   # funciona en Windows y Linux


def puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Servidor:
    """Un servidor MCP de verdad que responde 401 sin token válido, como las tarjetas."""
    def __init__(self, mcp: FastMCP, secreto=SECRETO):
        app = mcp.streamable_http_app()

        async def revisar(request, call_next):
            t = request.headers.get("authorization", "")
            try:
                jwt.decode(t.removeprefix("Bearer "), secreto, algorithms=["HS256"], options={"require": ["exp"]})
            except Exception:
                return PlainTextResponse("token inválido", status_code=401)
            return await call_next(request)
        app.add_middleware(BaseHTTPMiddleware, dispatch=revisar)
        self.puerto = puerto_libre()
        self.srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.puerto, log_level="error"))
        self.hilo = threading.Thread(target=self.srv.run, daemon=True)
        self.hilo.start()
        while not self.srv.started:
            pass
        self.url = f"http://127.0.0.1:{self.puerto}/mcp"

    def parar(self):
        self.srv.should_exit = True
        self.hilo.join(5)


ESTADO = {"citas": [], "fallar": False}


def servidor_soporte():
    m = FastMCP("soporte", stateless_http=True, json_response=True)

    @m.tool()
    def consultar_precio(producto: str) -> str:
        """Precio exacto de un producto del catálogo."""
        return '{"encontrado": true, "precio_q": "15.00", "fuente": "catalogo.csv fila 3"}' if producto == "ibuprofeno" else '{"encontrado": false}'

    @m.tool()
    def consultar_politica(pregunta: str) -> str:
        """Políticas de la farmacia."""
        return "Se aceptan devoluciones dentro de 7 días."

    @m.tool()
    def reindexar_catalogo() -> str:
        """Reconstruye el índice."""
        return "indexados 10 documentos"

    @m.resource("soporte://indice")
    def indice() -> str:
        return "índice de prueba"

    @m.resource("soporte://documentos/{id}")
    def documento(id: str) -> str:
        return f"documento {id}"

    @m.prompt()
    def atencion_cliente(pregunta: str) -> str:
        return f"Responde solo con lo recuperado. Pregunta: {pregunta}"
    return m


def servidor_citas():
    m = FastMCP("citas", stateless_http=True, json_response=True)

    @m.tool()
    def listar_servicios() -> str:
        """Servicios disponibles."""
        if ESTADO["fallar"]:
            raise RuntimeError("falla simulada")
        return "Vacunación, Toma de presión"

    @m.tool()
    def agendar_cita(servicio: str, sucursal: str, inicio: str) -> str:
        """Agenda una cita."""
        ESTADO["citas"].append((servicio, sucursal, inicio))
        return '{"cita_id": 77}'

    @m.tool()
    def mis_citas() -> str:
        """Citas del cliente."""
        return "[]"
    return m


@pytest.fixture(scope="module")
def servidores():
    s = {"soporte": Servidor(servidor_soporte()), "citas": Servidor(servidor_citas())}
    yield s
    for x in s.values():
        x.parar()


@pytest.fixture
def config_yaml(servidores, tmp_path, monkeypatch):
    srv = {"servidores": {k: {"etiqueta": k.title(), "url": v.url} for k, v in servidores.items()}}
    srv["servidores"]["medicina"] = {"etiqueta": "Medicina", "url": f"http://127.0.0.1:{puerto_libre()}/mcp"}   # nadie escucha: caída
    roles = {"confirmar": ["agendar_cita"], "roles": {
        "cliente": {"soporte": ["consultar_precio", "consultar_politica"], "citas": ["listar_servicios", "agendar_cita", "mis_citas"]},
        "gerente": {"soporte": ["consultar_precio", "reindexar_catalogo"], "citas": ["listar_servicios"], "medicina": ["diagnosticar"]}}}
    (tmp_path / "s.yaml").write_text(yaml.dump(srv), encoding="utf-8")
    (tmp_path / "r.yaml").write_text(yaml.dump(roles), encoding="utf-8")
    monkeypatch.setenv("SERVERS_YAML", str(tmp_path / "s.yaml"))
    monkeypatch.setenv("ROLES_YAML", str(tmp_path / "r.yaml"))


CLIENTE = Sesion(4, "cliente15", "cliente", cliente_id=15)
GERENTE = Sesion(1, "gerente", "gerente")


class ModeloGuion(BaseChatModel):
    """Modelo de lenguaje simulado: responde con un guion fijo (llamadas a herramientas y respuesta final)."""
    guion: list = []
    paso: int = 0

    def bind_tools(self, tools, **kw):
        return self

    @property
    def _llm_type(self):
        return "guion"

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        if self.paso >= len(self.guion):
            raise RuntimeError("el guion se acabó")
        m = self.guion[self.paso]
        self.paso += 1
        if isinstance(m, Exception):
            raise m
        return ChatResult(generations=[ChatGeneration(message=m)])


def llamada(nombre, args, i=1):
    return AIMessage(content="", tool_calls=[{"name": nombre, "args": args, "id": f"c{i}", "type": "tool_call"}])


# ------------------------------------------------------------------ descubrimiento y roles
async def test_el_rol_solo_recibe_sus_herramientas(config_yaml):
    _, t = await mcp_cliente.descubrir(CLIENTE)
    assert sorted(h.name for h in t["soporte"].herramientas) == ["consultar_politica", "consultar_precio"]
    assert "reindexar_catalogo" in t["soporte"].descartadas          # el servidor la ofrece pero el rol no la recibe
    assert "medicina" not in t                                         # tarjeta que el rol cliente no carga
    _, g = await mcp_cliente.descubrir(GERENTE)
    assert "reindexar_catalogo" in [h.name for h in g["soporte"].herramientas]


async def test_descubre_recursos_plantillas_y_prompts(config_yaml):
    _, t = await mcp_cliente.descubrir(CLIENTE)
    s = t["soporte"]
    assert [r["uri"] for r in s.recursos] == ["soporte://indice"]
    assert s.plantillas[0]["parametros"] == ["id"]
    assert s.prompts[0]["nombre"] == "atencion_cliente" and s.prompts[0]["argumentos"][0]["nombre"] == "pregunta"


async def test_tarjeta_caida_no_bloquea_a_las_demas(config_yaml):
    _, t = await mcp_cliente.descubrir(GERENTE)
    assert not t["medicina"].en_linea and t["medicina"].error
    assert t["soporte"].en_linea and t["citas"].en_linea


async def test_token_invalido_deja_la_tarjeta_caida(config_yaml, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "otro-secreto-" + "x" * 30)       # Robotín firma con un secreto distinto al de los servidores
    _, t = await mcp_cliente.descubrir(CLIENTE)
    assert not t["soporte"].en_linea and "401" in t["soporte"].error


async def test_leer_recurso_y_prompt(config_yaml):
    c, _ = await mcp_cliente.descubrir(CLIENTE)
    texto, traza = await mcp_cliente.leer_recurso(c, "soporte", "soporte://documentos/3")
    assert texto == "documento 3" and traza["tipo"] == "recurso"
    msgs, traza = await mcp_cliente.obtener_prompt(c, "soporte", "atencion_cliente", {"pregunta": "¿devoluciones?"})
    assert "¿devoluciones?" in msgs[0].content and traza["tipo"] == "prompt"


# ------------------------------------------------------------------ agente
async def robotin(sesion, guion):
    _, t = await mcp_cliente.descubrir(sesion)
    return agente.Robotin(sesion, t, ModeloGuion(guion=guion))


async def test_encadena_herramientas_y_registra_trazas(config_yaml):
    r = await robotin(CLIENTE, [llamada("consultar_precio", {"producto": "ibuprofeno"}),
                                llamada("consultar_politica", {"pregunta": "devoluciones"}, 2),
                                AIMessage("El ibuprofeno cuesta Q15.00 y las devoluciones son en 7 días.")])
    res = await r.responder([], "¿precio del ibuprofeno y devoluciones?")
    assert "Q15.00" in res.texto
    assert [(t["tarjeta"], t["nombre"]) for t in res.trazas] == [("soporte", "consultar_precio"), ("soporte", "consultar_politica")]
    assert res.trazas[0]["argumentos"] == {"producto": "ibuprofeno"} and "15.00" in res.trazas[0]["resultado"]
    assert res.trazas[0]["segundos"] >= 0 and not res.trazas[0]["error"]


async def test_accion_que_modifica_datos_espera_la_confirmacion(config_yaml):
    ESTADO["citas"].clear()
    r = await robotin(CLIENTE, [llamada("agendar_cita", {"servicio": "Vacunación", "sucursal": "Zona 1", "inicio": "2027-01-04T09:00"}),
                                AIMessage("Voy a agendar tu vacunación; confírmala con el botón.")])
    res = await r.responder([], "Agéndame una vacuna el 4 de enero a las 9")
    assert ESTADO["citas"] == []                                       # NO se ejecutó
    assert len(res.pendientes) == 1 and res.pendientes[0]["herramienta"] == "agendar_cita"
    salida, traza = await r.ejecutar_confirmada(res.pendientes[0])     # el usuario presiona «Confirmar»
    assert len(ESTADO["citas"]) == 1 and "77" in salida
    # una segunda llamada idéntica vuelve a quedar pendiente: la aprobación fue de un solo uso
    r2 = await robotin(CLIENTE, [llamada("agendar_cita", res.pendientes[0]["argumentos"]), AIMessage("pendiente")])
    assert len((await r2.responder([], "otra vez")).pendientes) == 1 and len(ESTADO["citas"]) == 1


async def test_el_modelo_no_ve_herramientas_fuera_del_rol(config_yaml):
    r = await robotin(CLIENTE, [])
    assert "reindexar_catalogo" not in [h.name for h in r.herramientas]
    assert "reindexar_catalogo" not in r._prompt


async def test_herramienta_que_falla_no_bloquea_la_conversacion(config_yaml):
    ESTADO["fallar"] = True
    try:
        r = await robotin(CLIENTE, [llamada("listar_servicios", {}), AIMessage("No pude consultar los servicios ahora.")])
        res = await r.responder([], "¿qué servicios hay?")
    finally:
        ESTADO["fallar"] = False
    assert res.trazas[0]["error"] and "No pude" in res.texto


async def test_proveedor_del_modelo_sin_respuesta(config_yaml):
    r = await robotin(CLIENTE, [ConnectionError("Ollama no responde")])
    res = await r.responder([], "hola")
    assert "no respondió" in res.texto and res.error


async def test_tarjeta_caida_en_medio_de_la_sesion(config_yaml, servidores):
    r = await robotin(CLIENTE, [llamada("consultar_precio", {"producto": "x"}), AIMessage("No puedo consultarlo ahora.")])
    servidores["soporte"].parar()                                       # se cae el servidor después del login
    try:
        res = await r.responder([], "precio de x")
    finally:
        servidores["soporte"] = Servidor(servidor_soporte())            # nuevo puerto; el resto de las pruebas no lo usa
    assert res.trazas[0]["error"] and "soporte" in res.trazas[0]["resultado"]


# ------------------------------------------------------------------ login
def test_verificar_clave_bcrypt():
    h = "$2a$06$mLrwJrKZ0st6zyV8/PLN/eySZybR55YfqWlYs1T4aM6IG2tOTQ5i."   # hash de cliente15 entregado por el tutor
    assert auth.verificar_clave("Cliente2026!", h) and not auth.verificar_clave("otra", h)
    assert not auth.verificar_clave("Cliente2026!", None)                # usuario inexistente


def test_el_token_de_sesion_lleva_rol_e_identidad():
    d = jwt.decode(CLIENTE.token(), SECRETO, algorithms=["HS256"])
    assert d["rol"] == "cliente" and d["cliente_id"] == 15 and d["exp"] > 0


@pytest.mark.skipif(not os.environ.get("AUTH_PW"), reason="requiere la base de la farmacia")
def test_login_contra_la_base():
    s = auth.autenticar("cliente15", "Cliente2026!")
    assert s and s.rol == "cliente" and s.cliente_id == 15
    assert auth.autenticar("cliente15", "mala") is None and auth.autenticar("noexiste", "x") is None
    f = auth.autenticar("farm.zona10", "Farmacia2026!")
    assert f.rol == "farmaceutico" and f.sucursal_id == 2


async def test_una_tarjeta_sin_resources_ni_prompts_sigue_en_linea(config_yaml):
    """Citas de prueba solo tiene tools: no ofrece resources ni prompts y aun así está en línea (como Marketing para el cliente)."""
    _, t = await mcp_cliente.descubrir(CLIENTE)
    assert t["citas"].en_linea and t["citas"].recursos == [] and t["citas"].prompts == [] and len(t["citas"].herramientas) == 3
