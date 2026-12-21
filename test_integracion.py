from pathlib import Path
import janus_swi as janus

# Ubicacion del proyecto
BASE_DIR = Path(__file__).resolve().parent

# Archivo principal de Prolog
PROLOG_FILE = BASE_DIR / "robotin_medicina" / "medicina.pl"


def iniciar_prolog():
    """Carga la base de conocimiento de Robotin."""
    if not PROLOG_FILE.exists():
        raise FileNotFoundError(
            f"No se encontro el archivo: {PROLOG_FILE}"
        )

    janus.consult(str(PROLOG_FILE))
    print("Base de conocimiento cargada correctamente.")


def probar_diagnostico():
    """Consulta el diagnostico del caso de demostracion."""

    resultado = janus.query_once(
        "diagnostico_mas_probable(caso_fiebre, Enfermedad, Puntaje)"
    )

    print("\nDIAGNOSTICO")
    print("Enfermedad:", resultado.get("Enfermedad"))
    print("Puntaje:", resultado.get("Puntaje"))


def probar_candidatas():
    """Obtiene las enfermedades candidatas."""

    resultado = janus.query_once(
        "lista_candidatas(caso_fiebre, Lista)"
    )

    print("\nENFERMEDADES CANDIDATAS")
    print(resultado.get("Lista"))

def probar_medicamentos():
    """Consulta medicamentos candidatos del modelo."""

    resultado = janus.query_once(
        "lista_medicamentos_seguros(caso_fiebre, dengue, Lista)"
    )

    print("\nMEDICAMENTOS CANDIDATOS")
    print(resultado.get("Lista"))

def probar_contradicciones():
    resultado = janus.query_once(
        "contradicciones_texto(caso_fiebre, Textos)"
    )

    print("\nCONTRADICCIONES")

    for contradiccion in resultado.get("Textos", []):
        print("-", contradiccion)


def probar_interacciones():
    resultado = janus.query_once(
        "interacciones_texto([ibuprofeno, aspirina], Textos)"
    )

    print("\nINTERACCIONES")

    for interaccion in resultado.get("Textos", []):
        print("-", interaccion)



if __name__ == "__main__":

    iniciar_prolog()

    probar_diagnostico()
    probar_candidatas()
    probar_contradicciones()
    probar_medicamentos()
    probar_interacciones()