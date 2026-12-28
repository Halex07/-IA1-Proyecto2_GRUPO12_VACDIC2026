"""Validación y normalización de entradas. Rechaza lo que está fuera de rango con un mensaje claro."""
import re
import unicodedata

EDAD_MIN, EDAD_MAX = 0, 120
PESO_MIN, PESO_MAX = 2.0, 300.0
MAX_ITEMS = 30
MAX_TEXTO = 60


class EntradaInvalida(ValueError):
    """Mensaje pensado para que el modelo (o el farmacéutico) corrija la solicitud."""


def normalizar(texto) -> str:
    """'Dolor de cuerpo' -> 'dolor_de_cuerpo' (minúsculas, sin acentos, sin símbolos)."""
    if not isinstance(texto, str):
        raise EntradaInvalida(f"Se esperaba texto y llegó {type(texto).__name__}.")
    t = unicodedata.normalize("NFKD", texto)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return t


def lista_de_textos(valor, campo, minimo=0, maximo=MAX_ITEMS):
    if valor is None:
        valor = []
    if isinstance(valor, str):                      # el modelo a veces manda "a, b"
        valor = [x for x in re.split(r"[,;\n]", valor) if x.strip()]
    if not isinstance(valor, (list, tuple)):
        raise EntradaInvalida(f"'{campo}' debe ser una lista de textos.")
    if len(valor) > maximo:
        raise EntradaInvalida(f"'{campo}' admite como máximo {maximo} elementos (llegaron {len(valor)}).")
    limpios = []
    for v in valor:
        n = normalizar(v)
        if not n:
            continue
        if len(n) > MAX_TEXTO:
            raise EntradaInvalida(f"Un elemento de '{campo}' es demasiado largo (máximo {MAX_TEXTO} caracteres).")
        if n not in limpios:
            limpios.append(n)
    if len(limpios) < minimo:
        raise EntradaInvalida(f"'{campo}' debe tener al menos {minimo} elemento(s).")
    return limpios


def paciente(edad, peso_kg, embarazo):
    """Devuelve (edad, peso, 'si'|'no') o lanza EntradaInvalida."""
    if isinstance(edad, bool) or not isinstance(edad, (int, float)) or int(edad) != edad:
        raise EntradaInvalida("La edad debe ser un número entero de años.")
    edad = int(edad)
    if not EDAD_MIN <= edad <= EDAD_MAX:
        raise EntradaInvalida(f"Edad fuera de rango: debe estar entre {EDAD_MIN} y {EDAD_MAX} años (recibido {edad}).")
    if isinstance(peso_kg, bool) or not isinstance(peso_kg, (int, float)):
        raise EntradaInvalida("El peso debe ser un número en kilogramos.")
    peso = float(peso_kg)
    if not PESO_MIN <= peso <= PESO_MAX:
        raise EntradaInvalida(f"Peso fuera de rango: debe estar entre {PESO_MIN:g} y {PESO_MAX:g} kg (recibido {peso:g}).")
    if not isinstance(embarazo, bool):
        raise EntradaInvalida("'embarazo' debe ser verdadero o falso.")
    if embarazo and not 10 <= edad <= 55:
        raise EntradaInvalida(f"Embarazo no es coherente con la edad indicada ({edad} años); revise los datos.")
    return edad, peso, "si" if embarazo else "no"
