from mcp.server import MCPServer
import prolog_service


# --------------------------------------------------
# SERVIDOR MCP DE MEDICINA
# --------------------------------------------------

mcp = MCPServer("Robotin-Medicina")


# --------------------------------------------------
# HERRAMIENTA 1: DIAGNOSTICAR
# --------------------------------------------------

@mcp.tool()
def diagnosticar(caso: str) -> dict:
    """
    Obtiene el diagnóstico lógico de un caso
    registrado en la base de conocimiento Prolog.
    """

    resultado = prolog_service.diagnosticar(caso)

    if resultado is None:
        return {
            "estado": "sin_resultados",
            "mensaje": "No se encontró un diagnóstico."
        }

    return resultado


# --------------------------------------------------
# HERRAMIENTA 2: ENFERMEDADES CANDIDATAS
# --------------------------------------------------

@mcp.tool()
def obtener_enfermedades_candidatas(caso: str) -> list:
    """
    Obtiene las enfermedades candidatas de un caso.
    """

    return prolog_service.obtener_enfermedades_candidatas(caso)


# --------------------------------------------------
# HERRAMIENTA 3: VERIFICAR INTERACCIONES
# --------------------------------------------------

@mcp.tool()
def verificar_interacciones(medicamentos: list[str]) -> list:
    """
    Consulta las interacciones entre medicamentos.
    """

    return prolog_service.verificar_interacciones(medicamentos)


# --------------------------------------------------
# INICIAR SERVIDOR
# --------------------------------------------------

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001
    )