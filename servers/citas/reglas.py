"""Reglas de negocio puras (sin base de datos ni Google): zona horaria, sucursales, plazos y espacios."""
import re
import unicodedata
from datetime import date, datetime, time, timedelta, timezone

# Guatemala está en UTC-6 todo el año (sin horario de verano), así que no hace falta la base de zonas horarias
# (que en Windows exige instalar tzdata). Es la zona America/Guatemala.
GT = timezone(timedelta(hours=-6), "America/Guatemala")
ZONA = "America/Guatemala"

SUCURSALES = {1: "Zona 1", 2: "Zona 10", 3: "Quetzaltenango", 4: "Escuintla"}
DIAS = {1: "lunes", 2: "martes", 3: "miércoles", 4: "jueves", 5: "viernes", 6: "sábado", 7: "domingo"}

PLAZO_CANCELACION_HORAS = 2
DIAS_MAX_ANTICIPACION = 90

POLITICA = (
    "Política de cancelación de citas\n"
    f"- Se puede cancelar hasta {PLAZO_CANCELACION_HORAS} horas antes de la hora de la cita. Después de ese plazo ya no es posible cancelar por este medio.\n"
    "- Reprogramar equivale a cancelar la cita y agendar una nueva, siempre dentro del plazo.\n"
    f"- Solo se agenda con fecha futura y hasta {DIAS_MAX_ANTICIPACION} días de anticipación.\n"
    "- Cada cliente solo puede ver y cancelar sus propias citas; el farmacéutico, las de su sucursal.\n"
    "- El cliente no recibe invitación de Google Calendar: la confirmación es el número de cita que entrega Robotín."
)


class EntradaInvalida(ValueError):
    """Mensaje claro para el usuario o el modelo."""


def normalizar(t) -> str:
    t = unicodedata.normalize("NFKD", str(t))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def sucursal_id(valor) -> int:
    if isinstance(valor, bool):
        raise EntradaInvalida("Sucursal inválida.")
    if isinstance(valor, int) or (isinstance(valor, str) and valor.strip().isdigit()):
        n = int(valor)
        if n in SUCURSALES:
            return n
    else:
        n = normalizar(valor).replace("sucursal ", "").replace(" ", "")
        for i, nombre in SUCURSALES.items():
            if n in (normalizar(nombre).replace(" ", ""), {1: "z1", 2: "z10", 3: "xela", 4: "escuintla"}[i]):
                return i
    raise EntradaInvalida(f"Sucursal inexistente: '{valor}'. Opciones: " + ", ".join(SUCURSALES.values()) + ".")


def parsear_fecha(texto) -> date:
    try:
        return date.fromisoformat(str(texto).strip()[:10])
    except ValueError:
        raise EntradaInvalida(f"Fecha inválida: '{texto}'. Use el formato AAAA-MM-DD (por ejemplo 2027-01-04).") from None


def parsear_inicio(texto) -> datetime:
    """'2027-01-04T09:00' (hora de Guatemala) o con desfase ('...-06:00', 'Z')."""
    try:
        t = str(texto).strip().replace(" ", "T", 1)
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        raise EntradaInvalida(f"Fecha y hora inválidas: '{texto}'. Use AAAA-MM-DDTHH:MM (por ejemplo 2027-01-04T09:00).") from None
    return d.replace(tzinfo=GT) if d.tzinfo is None else d.astimezone(GT)


def ahora() -> datetime:
    return datetime.now(GT)


def validar_futuro(inicio: datetime, ahora_: datetime):
    if inicio <= ahora_:
        raise EntradaInvalida("No se puede agendar en el pasado: elija una fecha y hora futuras.")
    if inicio > ahora_ + timedelta(days=DIAS_MAX_ANTICIPACION):
        raise EntradaInvalida(f"Solo se agenda con un máximo de {DIAS_MAX_ANTICIPACION} días de anticipación.")


def inicios_posibles(dia: date, abre: time, cierra: time, duracion_min: int):
    """Inicios válidos del día: desde la apertura, cada `duracion_min`, hasta que la cita termine antes del cierre."""
    d = timedelta(minutes=duracion_min)
    cur = datetime.combine(dia, abre, GT)
    fin_dia = datetime.combine(dia, cierra, GT)
    while cur + d <= fin_dia:
        yield cur
        cur += d


def se_traslapa(ini, fin, ocupados) -> bool:
    return any(ini < of and fin > oi for oi, of in ocupados)


def espacios_libres(dia, abre, cierra, duracion_min, ocupados, ahora_):
    d = timedelta(minutes=duracion_min)
    return [i for i in inicios_posibles(dia, abre, cierra, duracion_min)
            if i > ahora_ and not se_traslapa(i, i + d, ocupados)]


def fuera_de_plazo(inicio: datetime, ahora_: datetime) -> bool:
    return inicio - ahora_ < timedelta(hours=PLAZO_CANCELACION_HORAS)


def hhmm(d: datetime) -> str:
    return d.astimezone(GT).strftime("%H:%M")
