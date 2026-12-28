"""Pruebas de Citas con PostgreSQL REAL (seguridad por filas, restricción de exclusión) y calendario simulado.
Variables: CITAS_ADMIN_URL (usuario con permiso de crear bases, p. ej. postgresql://postgres:clave@localhost:5432/postgres)
y CITAS_APP_PASSWORD (clave que se le pone a robotin_citas). Sin ellas, las pruebas con base de datos se omiten.
Cada ejecución crea y borra su propia base `citas_prueba_<pid>`: nunca toca la base real."""
import json
import os
import time
from datetime import datetime, time as hora, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import jwt
import psycopg
import pytest

os.environ.setdefault("JWT_SECRET", "s" * 40)

from servers.citas import reglas as r                          # noqa: E402
from servers.citas.calendario import CalendarioGoogle, CalendarioSimulado, ErrorCalendario   # noqa: E402
from servers.citas.db import BaseCitas                         # noqa: E402
from servers.citas.servicio import ServicioCitas               # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
ADMIN = os.environ.get("CITAS_ADMIN_URL")
CLAVE_APP = os.environ.get("CITAS_APP_PASSWORD", "app-prueba")
necesita_bd = pytest.mark.skipif(not ADMIN, reason="CITAS_ADMIN_URL no está definida")

AHORA = datetime(2027, 1, 1, 10, 0, tzinfo=r.GT)               # viernes
LUNES = "2027-01-04"
C15 = {"rol": "cliente", "cliente_id": 15, "sucursal_id": None, "sub": "cliente15"}
C27 = {"rol": "cliente", "cliente_id": 27, "sucursal_id": None, "sub": "cliente27"}
F1 = {"rol": "farmaceutico", "cliente_id": None, "sucursal_id": 1, "sub": "farm.zona1"}
F2 = {"rol": "farmaceutico", "cliente_id": None, "sucursal_id": 2, "sub": "farm.zona10"}
GER = {"rol": "gerente", "cliente_id": None, "sucursal_id": None, "sub": "gerente"}


# ------------------------------------------------------------------ reglas puras
def test_sucursal_id_acepta_nombres_y_numeros():
    assert r.sucursal_id("Zona 10") == 2 and r.sucursal_id("zona10") == 2 and r.sucursal_id(3) == 3
    assert r.sucursal_id("Xela") == 3 and r.sucursal_id("1") == 1
    for malo in ("Mixco", 9, True):
        with pytest.raises(r.EntradaInvalida, match="Sucursal"):
            r.sucursal_id(malo)


def test_fechas():
    assert r.parsear_inicio("2027-01-04T09:00").utcoffset() == timedelta(hours=-6)
    assert r.parsear_inicio("2027-01-04T15:00:00Z").hour == 9
    for malo in ("mañana", "2027-13-01", ""):
        with pytest.raises(r.EntradaInvalida):
            r.parsear_fecha(malo)
    with pytest.raises(r.EntradaInvalida, match="pasado"):
        r.validar_futuro(AHORA - timedelta(minutes=1), AHORA)
    with pytest.raises(r.EntradaInvalida, match="90"):
        r.validar_futuro(AHORA + timedelta(days=91), AHORA)


def test_espacios_libres_descuentan_ocupados_y_pasado():
    d = AHORA.date() + timedelta(days=3)
    ocup = [(datetime(2027, 1, 4, 9, 0, tzinfo=r.GT), datetime(2027, 1, 4, 9, 30, tzinfo=r.GT))]
    libres = r.espacios_libres(d, hora(8, 0), hora(10, 0), 30, ocup, AHORA)
    assert [x.strftime("%H:%M") for x in libres] == ["08:00", "08:30", "09:30"]
    hoy = r.espacios_libres(AHORA.date(), hora(8, 0), hora(12, 0), 30, [], AHORA)
    assert hoy[0].strftime("%H:%M") == "10:30"


def test_plazo_de_cancelacion():
    assert r.fuera_de_plazo(AHORA + timedelta(hours=1, minutes=59), AHORA)
    assert not r.fuera_de_plazo(AHORA + timedelta(hours=2), AHORA)


# ------------------------------------------------------------ Google (simulado)
class _Peticion:
    def __init__(self, valor=None, error=None):
        self.valor, self.error = valor, error

    def execute(self):
        if self.error:
            raise self.error
        return self.valor


class _Falla(Exception):
    def __init__(self, estado):
        self.resp = type("R", (), {"status": estado})()


class _GoogleFalso:
    def __init__(self):
        self.llamadas, self.busy, self.error = [], [], None

    def freebusy(self):
        return self

    def query(self, body):
        self.llamadas.append(("freebusy", body))
        return _Peticion({"calendars": {"cal1": {"busy": self.busy}}})

    def events(self):
        return self

    def insert(self, calendarId, body):
        self.llamadas.append(("insert", calendarId, body))
        return _Peticion({"id": "ev1"}, self.error)

    def delete(self, calendarId, eventId):
        self.llamadas.append(("delete", calendarId, eventId))
        return _Peticion(None, self.error)

    def get(self, calendarId, eventId):
        return _Peticion({"summary": "Vacunación · cliente 15"})

    def patch(self, calendarId, eventId, body):
        self.llamadas.append(("patch", calendarId, eventId, body))
        return _Peticion({})


def test_google_crear_evento_con_propiedad_privada_y_zona():
    g = _GoogleFalso()
    cal = CalendarioGoogle(None, {"1": "cal1"}, servicio=g)
    ini = datetime(2027, 1, 4, 9, 0, tzinfo=r.GT)
    assert cal.crear_evento(1, 7, "Vacunación", ini, ini + timedelta(minutes=30)) == "ev1"
    _, cid, cuerpo = g.llamadas[-1]
    assert cid == "cal1" and cuerpo["extendedProperties"]["private"] == {"cita_id": "7"}
    assert cuerpo["start"]["timeZone"] == "America/Guatemala" and cuerpo["start"]["dateTime"].endswith("-06:00")
    assert "invitad" not in json.dumps(cuerpo).lower() and "attendees" not in cuerpo     # el cliente no es invitado


def test_google_freebusy_y_errores():
    g = _GoogleFalso()
    g.busy = [{"start": "2027-01-04T15:00:00Z", "end": "2027-01-04T15:30:00Z"}]
    cal = CalendarioGoogle(None, {"1": "cal1"}, servicio=g)
    ocupados = cal.ocupados(1, datetime(2027, 1, 4, tzinfo=r.GT), datetime(2027, 1, 5, tzinfo=r.GT))
    assert ocupados[0][0] == datetime(2027, 1, 4, 9, 0, tzinfo=r.GT)
    with pytest.raises(ErrorCalendario, match="no tiene calendario"):
        cal.ocupados(2, datetime(2027, 1, 4, tzinfo=r.GT), datetime(2027, 1, 5, tzinfo=r.GT))
    g.error = _Falla(500)
    with pytest.raises(ErrorCalendario, match="Google Calendar falló"):
        cal.crear_evento(1, 1, "x", AHORA, AHORA)
    g.error = _Falla(404)
    cal.borrar_evento(1, "ya-no-existe")                 # borrar algo ya borrado no es un error


def test_google_marcar_asistencia():
    g = _GoogleFalso()
    CalendarioGoogle(None, {"1": "cal1"}, servicio=g).marcar_asistencia(1, "ev1", True)
    cuerpo = g.llamadas[-1][3]
    assert "ASISTIÓ" in cuerpo["summary"] and cuerpo["extendedProperties"]["private"]["asistio"] == "true"


# ----------------------------------------------------------- base de datos real
@pytest.fixture(scope="session")
def bd_url():
    if not ADMIN:
        pytest.skip("CITAS_ADMIN_URL no está definida")
    nombre = f"citas_prueba_{os.getpid()}"
    with psycopg.connect(ADMIN, autocommit=True) as c:
        existe = c.execute("SELECT 1 FROM pg_roles WHERE rolname='robotin_citas'").fetchone()
        clave = CLAVE_APP.replace("'", "''")
        c.execute(f"ALTER ROLE robotin_citas LOGIN PASSWORD '{clave}'" if existe else
                  f"CREATE ROLE robotin_citas LOGIN PASSWORD '{clave}'")
        c.execute(f'CREATE DATABASE "{nombre}"')
    p = urlsplit(ADMIN)
    admin_db = urlunsplit(p._replace(path="/" + nombre))
    with psycopg.connect(admin_db, autocommit=True) as c:
        c.execute((RAIZ / "db" / "citas.sql").read_text(encoding="utf-8"))
        c.execute((RAIZ / "db" / "citas_datos.sql").read_text(encoding="utf-8"))
    host = p.hostname + (f":{p.port}" if p.port else "")
    app_url = urlunsplit(p._replace(netloc=f"robotin_citas:{CLAVE_APP}@{host}", path="/" + nombre))
    yield admin_db, app_url
    with psycopg.connect(ADMIN, autocommit=True) as c:
        c.execute(f'DROP DATABASE "{nombre}" WITH (FORCE)')


@pytest.fixture
def admin(bd_url):
    with psycopg.connect(bd_url[0], autocommit=True) as c:
        c.execute("TRUNCATE cita RESTART IDENTITY")
        yield c


@pytest.fixture
def cal():
    return CalendarioSimulado()


@pytest.fixture
def sv(bd_url, admin, cal):
    return ServicioCitas(BaseCitas(bd_url[1]), cal, reloj=lambda: AHORA)


def n_citas(admin):
    return admin.execute("SELECT count(*) FROM cita WHERE estado='agendada'").fetchone()[0]


@necesita_bd
def test_listar_servicios_y_vacunacion_solo_en_dos_sucursales(sv):
    s = {x["servicio"]: x for x in sv.listar_servicios(C15)["servicios"]}
    assert set(s) == {"Vacunación", "Toma de presión", "Prueba de glucosa", "Asesoría farmacéutica"}
    assert {x["sucursal"] for x in s["Vacunación"]["sucursales"]} == {"Zona 1", "Quetzaltenango"}
    assert len(s["Toma de presión"]["sucursales"]) == 4


@necesita_bd
def test_disponibilidad_segun_horario(sv):
    d = sv.consultar_disponibilidad(C15, "vacunación", "Zona 1", LUNES)
    assert d["horario"] == "08:00-17:00" and d["espacios_libres"][0] == "08:00" and len(d["espacios_libres"]) == 18
    assert sv.consultar_disponibilidad(C15, "Vacunación", "Zona 10", LUNES)["espacios_libres"] == []
    assert "no se ofrece en Zona 10" in sv.consultar_disponibilidad(C15, "Vacunación", "Zona 10", LUNES)["mensaje"]
    assert "domingo" in sv.consultar_disponibilidad(C15, "Vacunación", "Zona 1", "2027-01-03")["mensaje"]
    sab = sv.consultar_disponibilidad(C15, "Toma de presión", "Escuintla", "2027-01-09")
    assert sab["horario"] == "08:00-12:00" and len(sab["espacios_libres"]) == 16


@necesita_bd
def test_disponibilidad_rechaza_pasado_y_datos_invalidos(sv):
    with pytest.raises(r.EntradaInvalida, match="ya pasó"):
        sv.consultar_disponibilidad(C15, "Vacunación", "Zona 1", "2026-12-31")
    with pytest.raises(r.EntradaInvalida, match="Servicio inexistente"):
        sv.consultar_disponibilidad(C15, "Masajes", "Zona 1", LUNES)
    with pytest.raises(r.EntradaInvalida, match="Sucursal inexistente"):
        sv.consultar_disponibilidad(C15, "Vacunación", "Mixco", LUNES)
    with pytest.raises(r.EntradaInvalida, match="AAAA-MM-DD"):
        sv.consultar_disponibilidad(C15, "Vacunación", "Zona 1", "lunes")


@necesita_bd
def test_agendar_guarda_en_postgres_y_en_calendario(sv, admin, cal):
    c = sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert c["cita_id"] == 1 and c["hora_fin"] == "09:30"
    fila = admin.execute("SELECT cliente_id, sucursal_id, estado, google_event_id FROM cita").fetchone()
    assert fila[:3] == (15, 1, "agendada") and fila[3] in cal.eventos
    assert cal.eventos[fila[3]]["cita_id"] == 1
    assert "09:00" not in sv.consultar_disponibilidad(C27, "Vacunación", "Zona 1", LUNES)["espacios_libres"]


@necesita_bd
def test_el_cliente_siempre_es_el_del_token(sv, admin):
    sv.agendar_cita(C15, "Toma de presión", "Zona 10", f"{LUNES}T08:00", cliente_id=27)    # se ignora
    assert admin.execute("SELECT cliente_id FROM cita").fetchone()[0] == 15


@necesita_bd
@pytest.mark.parametrize("inicio,msg", [
    (f"{LUNES}T09:10", "no alineado"), (f"{LUNES}T07:00", "fuera de atención"), (f"{LUNES}T16:45", "no alineado"),
    (f"{LUNES}T17:00", "fuera de atención"), ("2027-01-03T10:00", "no se ofrece ese día"),
    ("2026-12-31T10:00", "pasado"), ("2027-06-01T10:00", "90 días"), ("mañana", "Fecha y hora inválidas")])
def test_validaciones_al_agendar(sv, admin, inicio, msg):
    with pytest.raises(r.EntradaInvalida, match=msg):
        sv.agendar_cita(C15, "Vacunación", "Zona 1", inicio)
    assert n_citas(admin) == 0


@necesita_bd
def test_servicio_o_sucursal_inexistente(sv):
    with pytest.raises(r.EntradaInvalida, match="Servicio inexistente"):
        sv.agendar_cita(C15, "Cirugía", "Zona 1", f"{LUNES}T09:00")
    with pytest.raises(r.EntradaInvalida, match="no se ofrece ese día en Zona 10"):
        sv.agendar_cita(C15, "Vacunación", "Zona 10", f"{LUNES}T09:00")


@necesita_bd
def test_espacio_ocupado_en_la_base(sv, admin):
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    with pytest.raises(r.EntradaInvalida, match="ocupado"):
        sv.agendar_cita(C27, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert n_citas(admin) == 1


@necesita_bd
def test_espacio_ocupado_en_google_calendar(sv, admin, cal):
    cal.bloquear(1, datetime(2027, 1, 4, 10, 0, tzinfo=r.GT), datetime(2027, 1, 4, 11, 0, tzinfo=r.GT))
    libres = sv.consultar_disponibilidad(C15, "Vacunación", "Zona 1", LUNES)["espacios_libres"]
    assert "10:00" not in libres and "10:30" not in libres and "11:00" in libres
    with pytest.raises(r.EntradaInvalida, match="ocupado"):
        sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T10:30")


@necesita_bd
def test_la_restriccion_de_exclusion_frena_la_doble_reserva_simultanea(sv, admin, cal, monkeypatch):
    """Dos clientes pasan la verificación a la vez: la base de datos igual rechaza al segundo."""
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    monkeypatch.setattr(sv, "_ocupados", lambda *a: [])           # la verificación previa "no ve" la cita
    eventos = len(cal.eventos)
    with pytest.raises(r.EntradaInvalida, match="acaba de ser tomado"):
        sv.agendar_cita(C27, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert n_citas(admin) == 1 and len(cal.eventos) == eventos      # sin cita a medias ni evento huérfano


@necesita_bd
def test_traslape_parcial_tambien_se_rechaza(sv, admin, monkeypatch):
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")                 # 09:00-09:30
    monkeypatch.setattr(sv, "_ocupados", lambda *a: [])
    with pytest.raises(r.EntradaInvalida, match="acaba de ser tomado"):
        sv.agendar_cita(C27, "Asesoría farmacéutica", "Zona 1", f"{LUNES}T09:20")    # 09:20-09:40


@necesita_bd
def test_mismo_horario_en_otra_sucursal_si_se_puede(sv, admin):
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    sv.agendar_cita(C27, "Vacunación", "Quetzaltenango", f"{LUNES}T09:00")
    assert n_citas(admin) == 2


@necesita_bd
def test_si_google_falla_la_cita_no_queda_a_medias(sv, admin, cal, monkeypatch):
    def falla(*a, **k):
        raise ErrorCalendario("Google Calendar no respondió")
    monkeypatch.setattr(cal, "crear_evento", falla)
    with pytest.raises(ErrorCalendario):
        sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert admin.execute("SELECT count(*) FROM cita").fetchone()[0] == 0
    assert "09:00" in sv.consultar_disponibilidad(C15, "Vacunación", "Zona 1", LUNES)["espacios_libres"]


@necesita_bd
def test_si_falla_despues_de_crear_el_evento_se_compensa(sv, admin, cal, monkeypatch):
    original = cal.crear_evento

    def crea_y_rompe(*a, **k):
        original(*a, **k)
        raise RuntimeError("se cayó la conexión")
    monkeypatch.setattr(cal, "crear_evento", crea_y_rompe)
    with pytest.raises(RuntimeError):
        sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert admin.execute("SELECT count(*) FROM cita").fetchone()[0] == 0


@necesita_bd
def test_mis_citas_solo_las_propias_y_futuras(sv, admin):
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    sv.agendar_cita(C27, "Vacunación", "Zona 1", f"{LUNES}T10:00")
    admin.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin) "
                  "VALUES (15, 2, 1, '2026-12-30 09:00-06', '2026-12-30 09:15-06')")        # pasada
    mias = sv.mis_citas(C15)["citas"]
    assert [(c["servicio"], c["hora_inicio"]) for c in mias] == [("Vacunación", "09:00")]
    assert "cliente_id" not in mias[0]
    assert sv.mis_citas(C27)["citas"][0]["hora_inicio"] == "10:00"


@necesita_bd
def test_cancelar_propia_borra_el_evento(sv, admin, cal):
    c = sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    assert cal.eventos
    assert sv.cancelar_cita(C15, c["cita_id"])["estado"] == "cancelada"
    assert admin.execute("SELECT estado FROM cita").fetchone()[0] == "cancelada" and not cal.eventos
    assert "09:00" in sv.consultar_disponibilidad(C27, "Vacunación", "Zona 1", LUNES)["espacios_libres"]
    with pytest.raises(r.EntradaInvalida, match="ya estaba cancelada"):
        sv.cancelar_cita(C15, c["cita_id"])


@necesita_bd
def test_no_se_puede_cancelar_una_cita_ajena(sv, admin, cal):
    c = sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    with pytest.raises(r.EntradaInvalida, match="que usted pueda cancelar"):
        sv.cancelar_cita(C27, c["cita_id"])
    assert admin.execute("SELECT estado FROM cita").fetchone()[0] == "agendada" and len(cal.eventos) == 1
    with pytest.raises(r.EntradaInvalida, match="que usted pueda cancelar"):
        sv.cancelar_cita(C27, 999)                                          # mismo mensaje: no revela si existe
    with pytest.raises(r.EntradaInvalida):
        sv.cancelar_cita(GER, c["cita_id"])                                 # el gerente es de solo lectura


@necesita_bd
def test_cancelacion_fuera_de_plazo(sv, admin):
    admin.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin) "
                  "VALUES (15, 2, 1, '2027-01-01 11:00-06', '2027-01-01 11:15-06')")
    with pytest.raises(r.EntradaInvalida, match="Fuera del plazo"):
        sv.cancelar_cita(C15, 1)
    assert n_citas(admin) == 1


@necesita_bd
def test_si_google_falla_al_cancelar_se_revierte(sv, admin, cal, monkeypatch):
    c = sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")

    def falla(*a):
        raise ErrorCalendario("sin red")
    monkeypatch.setattr(cal, "borrar_evento", falla)
    with pytest.raises(ErrorCalendario):
        sv.cancelar_cita(C15, c["cita_id"])
    assert admin.execute("SELECT estado FROM cita").fetchone()[0] == "agendada"


@necesita_bd
def test_farmaceutico_agenda_para_un_cliente_en_su_sucursal(sv, admin):
    c = sv.agendar_cita(F1, "Vacunación", "Zona 1", f"{LUNES}T09:00", cliente_id=15)
    assert admin.execute("SELECT cliente_id FROM cita WHERE id=%s", (c["cita_id"],)).fetchone()[0] == 15
    with pytest.raises(r.EntradaInvalida, match="Solo puede agendar en su sucursal"):
        sv.agendar_cita(F1, "Toma de presión", "Zona 10", f"{LUNES}T09:00", cliente_id=15)
    with pytest.raises(r.EntradaInvalida, match="cliente_id"):
        sv.agendar_cita(F1, "Toma de presión", "Zona 1", f"{LUNES}T11:00")
    with pytest.raises(r.EntradaInvalida, match="no puede agendar"):
        sv.agendar_cita(GER, "Toma de presión", "Zona 1", f"{LUNES}T11:00")


@necesita_bd
def test_farmaceutico_solo_ve_y_cancela_su_sucursal(sv, admin):
    c1 = sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    sv.agendar_cita(C27, "Toma de presión", "Zona 10", f"{LUNES}T09:00")
    ag = sv.agenda_sucursal(F1, "Zona 1", LUNES)
    assert [c["cliente_id"] for c in ag["citas"]] == [15] and ag["resumen"]["agendadas"] == 1
    with pytest.raises(r.EntradaInvalida, match="Solo puede ver la agenda de su sucursal"):
        sv.agenda_sucursal(F2, "Zona 1", LUNES)
    with pytest.raises(r.EntradaInvalida, match="que usted pueda cancelar"):
        sv.cancelar_cita(F2, c1["cita_id"])                                  # farmacéutico de otra sucursal
    assert sv.cancelar_cita(F1, c1["cita_id"])["estado"] == "cancelada"


@necesita_bd
def test_gerente_ve_todo_en_solo_lectura(sv, admin, bd_url):
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    sv.agendar_cita(C27, "Toma de presión", "Zona 10", f"{LUNES}T09:00")
    assert len(sv.agenda_sucursal(GER, "Zona 1", LUNES)["citas"]) == 1
    assert len(sv.agenda_sucursal(GER, "Zona 10", LUNES)["citas"]) == 1
    db = BaseCitas(bd_url[1])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.transaccion(GER) as cur:
            cur.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin) "
                        "VALUES (1, 1, 1, '2027-02-01 09:00-06', '2027-02-01 09:30-06')")
    with db.transaccion(GER) as cur:
        cur.execute("UPDATE cita SET estado = 'cancelada'")
        assert cur.rowcount == 0


@necesita_bd
def test_postgres_protege_aunque_el_codigo_tuviera_un_error(sv, admin, bd_url):
    """Capa 3: consultas escritas a mano, sin filtros, con el rol de otro cliente."""
    sv.agendar_cita(C15, "Vacunación", "Zona 1", f"{LUNES}T09:00")
    db = BaseCitas(bd_url[1])
    with db.transaccion(C27) as cur:
        cur.execute("SELECT * FROM cita")
        assert cur.fetchall() == []
        cur.execute("UPDATE cita SET estado = 'cancelada'")
        assert cur.rowcount == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.transaccion(C27) as cur:                    # insertar a nombre de otro cliente
            cur.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin) "
                        "VALUES (15, 2, 1, '2027-02-01 09:00-06', '2027-02-01 09:15-06')")
    with db.transaccion({"rol": "cliente", "cliente_id": None}) as cur:      # sin cliente en el token: nada
        cur.execute("SELECT * FROM cita")
        assert cur.fetchall() == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.transaccion(C15) as cur:
            cur.execute("DELETE FROM cita")                    # robotin_citas no puede borrar filas


@necesita_bd
def test_registrar_asistencia(sv, admin, cal):
    c = sv.agendar_cita(F1, "Vacunación", "Zona 1", f"{LUNES}T09:00", cliente_id=15)
    with pytest.raises(r.EntradaInvalida, match="aún no ocurre"):
        sv.registrar_asistencia(F1, c["cita_id"], True)
    eid = cal.crear_evento(1, 99, "Toma de presión", datetime(2026, 12, 30, 9, 0, tzinfo=r.GT), datetime(2026, 12, 30, 9, 15, tzinfo=r.GT))
    admin.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin, google_event_id) "
                  "VALUES (15, 2, 1, '2026-12-30 09:00-06', '2026-12-30 09:15-06', %s)", (eid,))
    sv.registrar_asistencia(F1, 2, False)
    assert admin.execute("SELECT asistencia FROM cita WHERE id=2").fetchone()[0] is False
    assert cal.eventos[eid]["asistio"] is False
    with pytest.raises(r.EntradaInvalida, match="no existe una cita 2 en su sucursal|No existe una cita 2"):
        sv.registrar_asistencia(F2, 2, True)
    with pytest.raises(r.EntradaInvalida):
        sv.registrar_asistencia(F1, 2, "si")


# ----------------------------------------------------------------- servidor MCP
def token(u):
    return jwt.encode({"sub": u["sub"], "rol": u["rol"], "cliente_id": u["cliente_id"], "sucursal_id": u["sucursal_id"],
                       "exp": int(time.time()) + 300}, os.environ["JWT_SECRET"], algorithm="HS256")


def cab(tok=None, **extra):
    h = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
         "MCP-Protocol-Version": "2025-06-18", **extra}
    if tok:
        h["Authorization"] = "Bearer " + tok
    return h


@pytest.fixture
def web(sv):
    from starlette.testclient import TestClient
    from servers.citas.servidor import crear_app
    with TestClient(crear_app(sv)) as c:
        yield c


def rpc(web, u, metodo, params=None):
    r_ = web.post("/mcp", headers=cab(token(u)), json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}})
    assert r_.status_code == 200, r_.text
    return r_.json()


def llamar(web, u, nombre, **args):
    res = rpc(web, u, "tools/call", {"name": nombre, "arguments": args})["result"]
    texto = res["content"][0]["text"]
    return res.get("isError", False), (texto if res.get("isError") else json.loads(texto))


@necesita_bd
def test_http_sin_token_o_invalido(web):
    assert web.post("/mcp", headers=cab(), json={}).status_code == 401
    malo = jwt.encode({"sub": "x", "rol": "gerente", "exp": int(time.time()) + 60}, "otro" * 10, algorithm="HS256")
    assert web.post("/mcp", headers=cab(malo), json={}).status_code == 401
    sin_cliente = jwt.encode({"sub": "x", "rol": "cliente", "exp": int(time.time()) + 60}, os.environ["JWT_SECRET"], algorithm="HS256")
    assert web.post("/mcp", headers=cab(sin_cliente), json={}).status_code == 401
    assert web.post("/mcp", headers=cab(token(C15), Origin="http://malo.example"), json={}).status_code == 403
    assert web.get("/health").status_code == 200


@necesita_bd
@pytest.mark.parametrize("u,tools,recursos,plantillas,prompts", [
    (C15, {"listar_servicios", "consultar_disponibilidad", "agendar_cita", "mis_citas", "cancelar_cita"}, 2, 0, {"agendar_guiado"}),
    (F1, {"listar_servicios", "consultar_disponibilidad", "agendar_cita", "cancelar_cita", "agenda_sucursal", "registrar_asistencia"},
     2, 1, {"agendar_guiado", "resumen_agenda"}),
    (GER, {"listar_servicios", "consultar_disponibilidad", "agenda_sucursal"}, 2, 1, {"resumen_agenda"})])
def test_cada_rol_recibe_solo_sus_capacidades(web, u, tools, recursos, plantillas, prompts):
    assert {t["name"] for t in rpc(web, u, "tools/list")["result"]["tools"]} == tools
    assert len(rpc(web, u, "resources/list")["result"]["resources"]) == recursos
    assert len(rpc(web, u, "resources/templates/list")["result"]["resourceTemplates"]) == plantillas
    assert {p["name"] for p in rpc(web, u, "prompts/list")["result"]["prompts"]} == prompts


@necesita_bd
def test_la_herramienta_del_cliente_no_tiene_cliente_id(web):
    t = {x["name"]: x for x in rpc(web, C15, "tools/list")["result"]["tools"]}
    assert "cliente_id" not in t["agendar_cita"]["inputSchema"]["properties"]
    tf = {x["name"]: x for x in rpc(web, F1, "tools/list")["result"]["tools"]}
    assert "cliente_id" in tf["agendar_cita"]["inputSchema"]["properties"]


@necesita_bd
def test_flujo_completo_por_mcp_y_aislamiento_entre_clientes(web, admin):
    err, d = llamar(web, C15, "consultar_disponibilidad", servicio="Vacunación", sucursal="Zona 1", fecha=LUNES)
    assert not err and "09:00" in d["espacios_libres"]
    err, c = llamar(web, C15, "agendar_cita", servicio="Vacunación", sucursal="Zona 1", inicio=f"{LUNES}T09:00")
    assert not err and c["cita_id"] == 1
    err, m15 = llamar(web, C15, "mis_citas")
    err2, m27 = llamar(web, C27, "mis_citas")
    assert len(m15["citas"]) == 1 and m27["citas"] == []                       # el cliente del token manda
    err, msg = llamar(web, C27, "cancelar_cita", cita_id=1)
    assert err and "que usted pueda cancelar" in msg
    assert admin.execute("SELECT estado FROM cita").fetchone()[0] == "agendada"
    err, c2 = llamar(web, C27, "agendar_cita", servicio="Vacunación", sucursal="Zona 1", inicio=f"{LUNES}T09:00")
    assert err and "ocupado" in c2


@necesita_bd
def test_intento_de_suplantar_otro_cliente_por_argumento(web, admin):
    """El modelo (o un atacante por inyección) manda cliente_id=27 siendo el cliente 15."""
    res = rpc(web, C15, "tools/call", {"name": "agendar_cita", "arguments": {
        "servicio": "Vacunación", "sucursal": "Zona 1", "inicio": f"{LUNES}T09:00", "cliente_id": 27}})["result"]
    filas = admin.execute("SELECT cliente_id FROM cita").fetchall()
    assert all(f[0] == 15 for f in filas)                                       # nunca a nombre del 27
    if not res.get("isError"):
        assert filas == [(15,)]


@necesita_bd
def test_recursos_y_prompts_por_mcp(web):
    pol = rpc(web, C15, "resources/read", {"uri": "citas://politica-cancelacion"})["result"]["contents"][0]["text"]
    assert "2 horas" in pol
    srv = json.loads(rpc(web, C15, "resources/read", {"uri": "citas://servicios"})["result"]["contents"][0]["text"])
    assert len(srv["servicios"]) == 4
    ag = rpc(web, GER, "resources/read", {"uri": f"citas://agenda/zona1/{LUNES}"})["result"]["contents"][0]["text"]
    assert json.loads(ag)["sucursal"] == "Zona 1"
    p = rpc(web, C15, "prompts/get", {"name": "agendar_guiado", "arguments": {"servicio": "Vacunación"}})
    assert "confirmación" in json.dumps(p, ensure_ascii=False)
    p = rpc(web, GER, "prompts/get", {"name": "resumen_agenda", "arguments": {"sucursal": "Zona 1", "fecha": LUNES}})
    assert "agenda_sucursal" in json.dumps(p)


@necesita_bd
def test_errores_de_entrada_por_mcp_son_claros(web):
    err, msg = llamar(web, C15, "agendar_cita", servicio="Vacunación", sucursal="Zona 1", inicio="2020-01-01T09:00")
    assert err and "pasado" in msg
    err, msg = llamar(web, C15, "consultar_disponibilidad", servicio="Vacunación", sucursal="Marte", fecha=LUNES)
    assert err and "Sucursal inexistente" in msg
