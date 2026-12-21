import asyncio
from mcp import Client


async def main():

    url = "http://127.0.0.1:8001/mcp"

    async with Client(url) as client:

        # Consultar herramientas disponibles
        resultado = await client.list_tools()

        print("\n========== HERRAMIENTAS MCP ==========")

        for herramienta in resultado.tools:
            print("-", herramienta.name)
            print("  ", herramienta.description)

        # Probar diagnostico
        print("\n========== DIAGNOSTICO ==========")

        diagnostico = await client.call_tool(
            "diagnosticar",
            {"caso": "caso_fiebre"}
        )

        print(diagnostico.structured_content)

        # Probar enfermedades candidatas
        print("\n========== ENFERMEDADES CANDIDATAS ==========")

        candidatas = await client.call_tool(
            "obtener_enfermedades_candidatas",
            {"caso": "caso_fiebre"}
        )

        print(candidatas.structured_content)

        # Probar interacciones
        print("\n========== INTERACCIONES ==========")

        interacciones = await client.call_tool(
            "verificar_interacciones",
            {
                "medicamentos": [
                    "ibuprofeno",
                    "aspirina"
                ]
            }
        )

        print(interacciones.structured_content)


if __name__ == "__main__":
    asyncio.run(main())