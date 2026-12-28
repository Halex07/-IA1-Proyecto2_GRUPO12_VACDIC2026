"""Tarjeta de Medicina · servidor MCP (Streamable HTTP, sin estado) · puerto 8001.

Ejecutar desde la raíz del repositorio:
    python -m servers.medicina.servidor
"""
import functools
import json
import os
from typing import Annotated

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

from .auth import Autenticacion
from .existencias import ErrorExistencias
from .prolog import ErrorProlog
from .servicio import Servicio
from .validacion import EntradaInvalida

PUERTO = int(os.environ.get("PUERTO", "8001"))

Sintomas = Annotated[list[str], Field(description="Síntomas y signos en español, p. ej. ['fiebre', 'dolor de cuerpo']. Incluya signos de alarma si los hay (dificultad para respirar, dolor de pecho, sangrado...).")]
Edad = Annotated[int, Field(description="Edad en años (0 a 120).")]
Peso = Annotated[float, Field(description="Peso en kilogramos (2 a 300).")]
Embarazo = Annotated[bool, Field(description="Verdadero si la paciente está embarazada.")]
Alergias = Annotated[list[str], Field(description="Alergias conocidas, p. ej. ['penicilina']. Lista vacía si no tiene.")]
MedsActuales = Annotated[list[str], Field(description="Medicamentos que el paciente toma ahora. Lista vacía si ninguno.")]


def _envolver(coro_fn):
    """Convierte los errores de entrada o de infraestructura en mensajes claros para el modelo."""
    @functools.wraps(coro_fn)
    async def f(*a, **k):
        try:
            return await coro_fn(*a, **k)
        except EntradaInvalida as e:
            raise ToolError(str(e)) from None
        except ErrorExistencias as e:
            raise ToolError(f"No se pudieron consultar las existencias: {e}") from None
        except ErrorProlog as e:
            raise ToolError(f"El motor de Prolog falló: {e}") from None
    return f


def crear_servidor(servicio: Servicio):
    mcp = _Servidor("medicina", instructions=(
        "Sistema experto en Prolog de la farmacia. Flujo: diagnosticar -> recomendar_medicamento -> "
        "revisar_existencias -> (si no hay) sugerir_alternativa. Si hay signo de alarma, referir y no recomendar. "
        "Nunca invente dosis: use solo la dosis de referencia que devuelven las herramientas."))

    @mcp.tool(description="Consulta el motor de Prolog con los síntomas del paciente. Devuelve los diagnósticos compatibles con "
                          "su nivel de probabilidad (alto, medio, bajo), los criterios cumplidos y la justificación lógica, "
                          "los signos de alarma detectados y si hay que referir al médico o a emergencias.")
    @_envolver
    async def diagnosticar(sintomas: Sintomas, edad: Edad, peso_kg: Peso, embarazo: Embarazo = False,
                           alergias: Alergias = [], medicamentos_actuales: MedsActuales = []):   # noqa: B006
        return await servicio.diagnosticar(sintomas, edad, peso_kg, embarazo, alergias, medicamentos_actuales)

    @mcp.tool(description="Devuelve los medicamentos seguros para ese paciente con su dosis de referencia del catálogo, y los "
                          "descartados con el motivo (contraindicación, alergia, interacción o edad). Si hay signo de alarma "
                          "no recomienda y refiere. Pase en 'sintomas' los signos de alarma que conozca.")
    @_envolver
    async def recomendar_medicamento(diagnostico: Annotated[str, Field(description="Enfermedad, p. ej. 'dengue', 'influenza', 'gastritis' (la que devolvió diagnosticar).")],
                                     edad: Edad, peso_kg: Peso, embarazo: Embarazo = False, alergias: Alergias = [],   # noqa: B006
                                     medicamentos_actuales: MedsActuales = [],                                         # noqa: B006
                                     sintomas: Annotated[list[str], Field(description="Opcional: síntomas del paciente, para detectar signos de alarma.")] = []):  # noqa: B006
        return await servicio.recomendar_medicamento(diagnostico, edad, peso_kg, embarazo, alergias,
                                                     medicamentos_actuales, sintomas)

    @mcp.tool(description="Devuelve cada par de medicamentos que interactúa, con la gravedad (leve, moderada, grave) y la explicación.")
    @_envolver
    async def verificar_interacciones(medicamentos: Annotated[list[str], Field(description="Al menos dos medicamentos, p. ej. ['ibuprofeno', 'aspirina'].")]):
        return await servicio.verificar_interacciones(medicamentos)

    @mcp.tool(description="Devuelve las unidades disponibles del medicamento en la sucursal o, si no se indica, en todas las sucursales con existencias.")
    @_envolver
    async def revisar_existencias(medicamento: Annotated[str, Field(description="Medicamento o principio activo, p. ej. 'paracetamol'.")],
                                  sucursal: Annotated[str | None, Field(description="Opcional: Zona 1, Zona 10, Quetzaltenango o Escuintla.")] = None):
        return await servicio.revisar_existencias(medicamento, sucursal)

    @mcp.tool(description="Propone medicamentos equivalentes (mismo principio activo, genérico u otra opción terapéutica) que no estén "
                          "contraindicados para el paciente y que tengan existencias en la sucursal.")
    @_envolver
    async def sugerir_alternativa(medicamento: Annotated[str, Field(description="Medicamento que no está disponible o no conviene.")],
                                  sucursal: Annotated[str, Field(description="Zona 1, Zona 10, Quetzaltenango o Escuintla.")],
                                  edad: Edad, peso_kg: Peso, embarazo: Embarazo = False, alergias: Alergias = [],   # noqa: B006
                                  medicamentos_actuales: MedsActuales = [],                                         # noqa: B006
                                  sintomas: Annotated[list[str], Field(description="Opcional: síntomas del paciente.")] = []):  # noqa: B006
        return await servicio.sugerir_alternativa(medicamento, sucursal, edad, peso_kg, embarazo, alergias,
                                                  medicamentos_actuales, sintomas)

    def _json(datos):
        return json.dumps(datos, ensure_ascii=False, indent=2)

    @mcp.resource("medicina://enfermedades", name="enfermedades", mime_type="application/json",
                  description="Enfermedades de la base de conocimiento con sus criterios de diagnóstico y de exclusión.")
    def enfermedades() -> str:
        return _json(servicio.enfermedades())

    @mcp.resource("medicina://medicamentos/{principio_activo}", name="ficha_medicamento", mime_type="application/json",
                  description="Ficha del medicamento: indicaciones, contraindicaciones, interacciones, dosis de referencia y si requiere receta.")
    def ficha_medicamento(principio_activo: str) -> str:
        try:
            return _json(servicio.ficha(principio_activo))
        except EntradaInvalida as e:
            raise ValueError(str(e)) from None

    @mcp.resource("medicina://signos-alarma", name="signos_alarma", mime_type="application/json",
                  description="Signos de alarma y a dónde referir en cada caso (médico o emergencias).")
    def signos_alarma() -> str:
        return _json(servicio.signos_alarma())

    @mcp.prompt(description="Guía para encadenar diagnosticar, recomendar_medicamento, revisar_existencias y sugerir_alternativa.")
    def consulta_paciente(sintomas: str, edad: str, sucursal: str) -> str:
        return (f"Atiende a un paciente de {edad} años con: {sintomas}. Sucursal: {sucursal}.\n"
                "1. Si faltan peso, alergias, embarazo o medicamentos actuales, pídaselos al farmacéutico antes de continuar.\n"
                "2. Llame a diagnosticar. Si hay signo de alarma, refiera (médico o emergencias) y NO recomiende medicamentos.\n"
                "3. Llame a recomendar_medicamento con el diagnóstico de mayor probabilidad y los mismos datos del paciente.\n"
                f"4. Para cada medicamento seguro, llame a revisar_existencias en {sucursal}.\n"
                "5. Si no hay existencias, llame a sugerir_alternativa.\n"
                "6. Use solo las dosis que devuelvan las herramientas; no invente ninguna.\n"
                "7. Cierre con el aviso: esta orientación no sustituye a un profesional de la salud.")

    @mcp.prompt(description="Revisa el tratamiento actual de un paciente con verificar_interacciones y explica los riesgos.")
    def revisar_tratamiento(medicamentos_actuales: str) -> str:
        return (f"Revise el tratamiento actual del paciente: {medicamentos_actuales}.\n"
                "1. Llame a verificar_interacciones con todos los medicamentos.\n"
                "2. Explique cada interacción encontrada con su gravedad y qué vigilar.\n"
                "3. Si algún medicamento aparece sin datos, dígalo claramente.\n"
                "4. Cierre con el aviso: esta orientación no sustituye a un profesional de la salud.")

    return mcp


def crear_app(servicio: Servicio = None):
    """App ASGI con autenticación. La protección de Host del SDK se desactiva: el servidor se alcanza por Tailscale
    y el control de origen y de token lo hace Autenticacion."""
    mcp = crear_servidor(servicio or Servicio())
    seg = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    if _V2:
        app = mcp.streamable_http_app(stateless_http=True, json_response=True, transport_security=seg)
    else:
        mcp.settings.stateless_http, mcp.settings.json_response = True, True
        mcp.settings.transport_security = seg
        app = mcp.streamable_http_app()
    return Autenticacion(app)


def main():
    import uvicorn
    uvicorn.run(crear_app(), host=os.environ.get("HOST", "0.0.0.0"), port=PUERTO)


if __name__ == "__main__":
    main()
