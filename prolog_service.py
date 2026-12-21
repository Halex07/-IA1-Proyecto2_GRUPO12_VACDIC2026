from pathlib import Path
import re
import janus_swi as janus


# --------------------------------------------------
# CONFIGURACION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROLOG_FILE = BASE_DIR / "robotin_medicina" / "medicina.pl"

_prolog_iniciado = False


# --------------------------------------------------
# INICIALIZAR MOTOR PROLOG
# --------------------------------------------------

def iniciar_prolog():
    """
    Carga la base de conocimiento Prolog una sola vez.
    """

    global _prolog_iniciado

    if _prolog_iniciado:
        return

    if not PROLOG_FILE.exists():
        raise FileNotFoundError(
            f"No se encontro el archivo: {PROLOG_FILE}"
        )

    janus.consult(str(PROLOG_FILE))

    _prolog_iniciado = True

    print("Motor Prolog iniciado correctamente.")


# --------------------------------------------------
# VALIDACIONES
# --------------------------------------------------

def validar_atomo(valor):
    """
    Valida identificadores que se utilizaran como atomos
    de Prolog. Evita introducir consultas arbitrarias.
    """

    if not isinstance(valor, str):
        raise TypeError("El valor debe ser una cadena.")

    if not re.fullmatch(r"[a-z][a-zA-Z0-9_]*", valor):
        raise ValueError(f"Atomo Prolog no valido: {valor}")

    return valor


def consultar(consulta):
    """
    Ejecuta una consulta en Prolog.
    """

    iniciar_prolog()

    resultado = janus.query_once(consulta)

    return resultado or {}


# --------------------------------------------------
# DIAGNOSTICO
# --------------------------------------------------

def diagnosticar(caso):
    caso = validar_atomo(caso)

    resultado = consultar(
        f"diagnostico_mas_probable({caso}, Enfermedad, Puntaje)"
    )

    if not resultado:
        return None

    return {
        "enfermedad": resultado.get("Enfermedad"),
        "puntaje": resultado.get("Puntaje")
    }


# --------------------------------------------------
# ENFERMEDADES CANDIDATAS
# --------------------------------------------------

def obtener_enfermedades_candidatas(caso):
    caso = validar_atomo(caso)

    resultado = consultar(
        f"lista_candidatas({caso}, Lista)"
    )

    return resultado.get("Lista", [])


# --------------------------------------------------
# CONTRADICCIONES
# --------------------------------------------------

def obtener_contradicciones(caso):
    caso = validar_atomo(caso)

    resultado = consultar(
        f"contradicciones_texto({caso}, Textos)"
    )

    return resultado.get("Textos", [])


# --------------------------------------------------
# MEDICAMENTOS SEGUROS
# --------------------------------------------------

def obtener_medicamentos_seguros(caso, enfermedad):
    caso = validar_atomo(caso)
    enfermedad = validar_atomo(enfermedad)

    resultado = consultar(
        f"lista_medicamentos_seguros({caso}, {enfermedad}, Lista)"
    )

    return resultado.get("Lista", [])


# --------------------------------------------------
# INTERACCIONES
# --------------------------------------------------

def verificar_interacciones(medicamentos):
    if not isinstance(medicamentos, list):
        raise TypeError("Los medicamentos deben enviarse en una lista.")

    medicamentos = [
        validar_atomo(medicamento)
        for medicamento in medicamentos
    ]

    lista_prolog = "[" + ",".join(medicamentos) + "]"

    resultado = consultar(
        f"interacciones_texto({lista_prolog}, Textos)"
    )

    interacciones = resultado.get("Textos", [])

    # Evita duplicados cuando los medicamentos aparecen
    # en orden inverso.
    unicas = []
    pares_vistos = set()

    for interaccion in interacciones:
        import re

        coincidencia = re.fullmatch(
            r"interaccion\(([^,]+),([^,]+),(.+)\)",
            interaccion
        )

        if coincidencia:
            medicamento_a = coincidencia.group(1)
            medicamento_b = coincidencia.group(2)
            descripcion = coincidencia.group(3)

            clave = (
                tuple(sorted([medicamento_a, medicamento_b])),
                descripcion
            )

            if clave not in pares_vistos:
                pares_vistos.add(clave)
                unicas.append(interaccion)
        else:
            if interaccion not in unicas:
                unicas.append(interaccion)

    return unicas