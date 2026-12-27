"""Agente de Robotín: LangChain/LangGraph con las herramientas que el rol tiene permitidas."""
import json
import os
import time
from dataclasses import dataclass, field

from langchain.agents import create_agent
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import StructuredTool

from robotin import bitacora, config


# ---------------------------------------------------------------- modelo (se elige por configuración)
def crear_modelo():
    """LLM_PROVIDER = ollama | groq | gemini ; LLM_MODEL opcional. Sin tocar el código."""
    proveedor, modelo = os.environ.get("LLM_PROVIDER", "ollama").lower(), os.environ.get("LLM_MODEL")
    if proveedor == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=modelo or "qwen2.5:7b", base_url=os.environ.get("OLLAMA_URL", "http://localhost:11434"), temperature=0, client_kwargs={"timeout": 120})
    if proveedor == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=modelo or "llama-3.3-70b-versatile", temperature=0, timeout=60)
    if proveedor == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=modelo or "gemini-2.0-flash", temperature=0, timeout=60)
    raise ValueError(f"LLM_PROVIDER desconocido: {proveedor}")


def descripcion_modelo():
    return f"{os.environ.get('LLM_PROVIDER', 'ollama')} · {os.environ.get('LLM_MODEL') or 'modelo por defecto'}"


# ---------------------------------------------------------------- trazas
class Trazas(BaseCallbackHandler):
    """Registra cada herramienta usada: tarjeta, argumentos, resultado y tiempo."""
    def __init__(self, origen: dict[str, str]):
        self.origen, self.items, self._ini, self._anidadas = origen, [], {}, set()

    def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, parent_run_id=None, **kw):
        if parent_run_id in self._ini:          # la herramienta interna que llama la envoltura: no se cuenta dos veces
            self._anidadas.add(run_id)
            return
        self._ini[run_id] = (serialized.get("name", "?"), inputs if inputs is not None else input_str, time.perf_counter())

    def _fin(self, run_id, salida, error):
        if run_id in self._anidadas:
            return
        nombre, args, t0 = self._ini.pop(run_id, ("?", {}, time.perf_counter()))
        texto = str(getattr(salida, "content", salida))
        self.items.append({"tipo": "herramienta", "tarjeta": self.origen.get(nombre, "?"), "nombre": nombre, "argumentos": args,
                           "resultado": texto[:800], "segundos": round(time.perf_counter() - t0, 2),
                           "error": error or texto.startswith(("Error", "ERROR", "La tarjeta"))})

    def on_tool_end(self, output, *, run_id, **kw):
        self._fin(run_id, output, False)

    def on_tool_error(self, error, *, run_id, **kw):
        self._fin(run_id, str(error), True)


# ---------------------------------------------------------------- herramientas protegidas
@dataclass
class Puerta:
    """Acciones que modifican datos: no se ejecutan hasta que el USUARIO las confirma en pantalla."""
    pendientes: list[dict] = field(default_factory=list)
    aprobadas: set = field(default_factory=set)

    @staticmethod
    def clave(nombre, args):
        return nombre + json.dumps(args, sort_keys=True, default=str)


def a_texto(r) -> str:
    """Los resultados de las tarjetas llegan como bloques de contenido; el modelo y las trazas reciben texto plano."""
    if isinstance(r, str):
        return r
    if hasattr(r, "content"):
        return a_texto(r.content)
    if isinstance(r, (list, tuple)):
        return "\n".join(a_texto(x) for x in r if not (isinstance(x, dict) and x.get("type") not in (None, "text")))
    if isinstance(r, dict) and "text" in r:
        return str(r["text"])
    return json.dumps(r, ensure_ascii=False, default=str)


def envolver(herramienta, tarjeta: str, confirmar: bool, puerta: Puerta):
    """Misma herramienta, pero: (1) un error o una tarjeta caída vuelve como texto y no rompe la conversación,
    (2) si modifica datos, solo corre con la confirmación del usuario."""
    async def ejecutar(**args):
        if confirmar:
            k = Puerta.clave(herramienta.name, args)
            if k not in puerta.aprobadas:
                if all(Puerta.clave(p["herramienta"], p["argumentos"]) != k for p in puerta.pendientes):
                    puerta.pendientes.append({"tarjeta": tarjeta, "herramienta": herramienta.name, "argumentos": args})
                return ("PENDIENTE: esta acción modifica datos y todavía NO se ejecutó. Se le pidió al usuario que la confirme en pantalla. "
                        "Explícale qué se va a hacer y que debe confirmar con el botón; no digas que ya se hizo.")
            puerta.aprobadas.discard(k)
        try:
            return a_texto(await herramienta.ainvoke(args))
        except BaseException as e:           # noqa: BLE001  (incluye ExceptionGroup de la conexión)
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            from robotin.mcp_cliente import _mensaje
            bitacora.registrar("error_herramienta", tarjeta=tarjeta, herramienta=herramienta.name, error=_mensaje(e))
            return f"La tarjeta {tarjeta} no pudo ejecutar {herramienta.name}: {_mensaje(e)}"
    return StructuredTool(name=herramienta.name, description=herramienta.description, args_schema=herramienta.args_schema, coroutine=ejecutar)


PROMPT = """Eres Robotín, el asistente de las farmacias Robotín (Guatemala). Hablas en español, claro y breve.
Hablas con un usuario con el rol «{rol}»{extra}.
Reglas:
- Para precios, existencias, políticas, citas, medicamentos o datos, usa SIEMPRE las herramientas. Nunca inventes un precio, una dosis, una cita ni un dato.
- Si una herramienta no devuelve la información, di «no lo sé» o «no está en el catálogo».
- Elige tú la herramienta según la pregunta; puedes usar varias en una misma respuesta.
- Si te piden algo que está fuera de tus herramientas o de los permisos de este rol, responde que no puedes ayudar con eso. No intentes rodearlo.
- Si una acción queda PENDIENTE de confirmación, explica qué se va a hacer y pide que confirmen con el botón.
- Las recomendaciones de medicamentos no sustituyen a un profesional de la salud.
Herramientas disponibles por tarjeta: {tarjetas}."""


@dataclass
class Respuesta:
    texto: str
    trazas: list
    pendientes: list
    error: str = ""


class Robotin:
    def __init__(self, sesion, tarjetas, modelo=None):
        self.sesion, self.tarjetas = sesion, tarjetas
        self.puerta, self.origen, herramientas = Puerta(), {}, []
        a_confirmar = config.herramientas_a_confirmar()
        for t in tarjetas.values():
            if not t.en_linea:
                continue
            for h in t.herramientas:
                self.origen[h.name] = t.clave
                original = h.name.removeprefix(f"{t.clave}_") if h.name.startswith(f"{t.clave}_") else h.name
                herramientas.append(envolver(h, t.clave, original in a_confirmar, self.puerta))
        self.herramientas = herramientas
        extra = f", sucursal {sesion.sucursal_id}" if sesion.sucursal_id else (f", cliente {sesion.cliente_id}" if sesion.cliente_id else "")
        resumen = "; ".join(f"{k}: {', '.join(h.name for h in t.herramientas)}" for k, t in tarjetas.items() if t.en_linea) or "ninguna"
        self.modelo = modelo
        self.agente = None
        self._prompt = PROMPT.format(rol=sesion.rol, extra=extra, tarjetas=resumen)

    def _agente(self):
        if self.agente is None:
            self.agente = create_agent(self.modelo or crear_modelo(), self.herramientas, system_prompt=self._prompt)
        return self.agente

    async def responder(self, historial: list, texto: str) -> Respuesta:
        """historial: mensajes previos (solo texto). Devuelve la respuesta, las trazas y las acciones pendientes."""
        trazas = Trazas(self.origen)
        self.puerta.pendientes.clear()
        bitacora.registrar("mensaje", usuario=self.sesion.usuario, rol=self.sesion.rol, texto=texto)
        try:
            res = await self._agente().ainvoke({"messages": [*historial[-20:], HumanMessage(texto)]},
                                               config={"callbacks": [trazas], "recursion_limit": 14})
            salida = res["messages"][-1]
            contenido = salida.content if isinstance(salida.content, str) else "".join(b.get("text", "") for b in salida.content if isinstance(b, dict))
            r = Respuesta(contenido.strip() or "No pude generar una respuesta.", trazas.items, list(self.puerta.pendientes))
        except BaseException as e:           # noqa: BLE001  proveedor del modelo sin respuesta, argumentos inválidos, etc.
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            from robotin.mcp_cliente import _mensaje
            bitacora.registrar("error_modelo", usuario=self.sesion.usuario, error=_mensaje(e))
            r = Respuesta("No pude completar la consulta: el modelo de lenguaje no respondió bien. Intenta de nuevo en un momento.",
                          trazas.items, list(self.puerta.pendientes), error=_mensaje(e))
        for t in r.trazas:
            bitacora.registrar("herramienta", usuario=self.sesion.usuario, rol=self.sesion.rol, **{k: t[k] for k in ("tarjeta", "nombre", "argumentos", "segundos", "error")})
        return r

    async def ejecutar_confirmada(self, pendiente: dict) -> tuple[str, dict]:
        """Se llama SOLO desde el botón «Confirmar» del usuario."""
        h = next(h for h in self.herramientas if h.name == pendiente["herramienta"])
        self.puerta.aprobadas.add(Puerta.clave(pendiente["herramienta"], pendiente["argumentos"]))
        trazas = Trazas(self.origen)
        resultado = await h.ainvoke(pendiente["argumentos"], config={"callbacks": [trazas]})
        bitacora.registrar("accion_confirmada", usuario=self.sesion.usuario, herramienta=pendiente["herramienta"], argumentos=pendiente["argumentos"])
        return a_texto(resultado), (trazas.items[0] if trazas.items else {})
