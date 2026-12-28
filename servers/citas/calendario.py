"""Google Calendar (cuenta de servicio) y un calendario simulado para pruebas y demostraciones sin credenciales."""
import itertools
import json
import os

from .reglas import GT, ZONA, SUCURSALES


class ErrorCalendario(RuntimeError):
    pass


class CalendarioSimulado:
    """Mismo contrato que CalendarioGoogle, en memoria. `fallar` simula una caída de Google."""
    nombre = "simulado"

    def __init__(self, sucursales=SUCURSALES.keys()):
        self.sucursales = set(sucursales)
        self.eventos = {}                # id -> dict
        self.fallar = False
        self._ids = itertools.count(1)

    def _revisar(self, suc):
        if self.fallar:
            raise ErrorCalendario("Google Calendar no respondió (simulado).")
        if suc not in self.sucursales:
            raise ErrorCalendario(f"La sucursal {SUCURSALES.get(suc, suc)} no tiene calendario configurado.")

    def ocupados(self, suc, desde, hasta):
        self._revisar(suc)
        return [(e["inicio"], e["fin"]) for e in self.eventos.values()
                if e["sucursal"] == suc and e["inicio"] < hasta and e["fin"] > desde]

    def crear_evento(self, suc, cita_id, titulo, inicio, fin):
        self._revisar(suc)
        eid = f"sim{next(self._ids)}"
        self.eventos[eid] = {"sucursal": suc, "cita_id": cita_id, "titulo": titulo, "inicio": inicio, "fin": fin,
                             "asistio": None}
        return eid

    def borrar_evento(self, suc, evento_id):
        self._revisar(suc)
        self.eventos.pop(evento_id, None)

    def marcar_asistencia(self, suc, evento_id, asistio):
        self._revisar(suc)
        if evento_id in self.eventos:
            self.eventos[evento_id]["asistio"] = asistio

    def bloquear(self, suc, inicio, fin, titulo="Ocupado (evento externo)"):
        """Evento creado a mano en el calendario por el personal: sirve para probar freebusy."""
        eid = f"ext{next(self._ids)}"
        self.eventos[eid] = {"sucursal": suc, "cita_id": None, "titulo": titulo, "inicio": inicio, "fin": fin, "asistio": None}
        return eid


class CalendarioGoogle:
    """Un calendario por sucursal. Credenciales: cuenta de servicio (archivo JSON que NO va al repositorio)."""
    nombre = "google"

    def __init__(self, ruta_credenciales, calendarios, servicio=None):
        self.calendarios = {int(k): v for k, v in calendarios.items()}
        if servicio is None:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build
            cred = service_account.Credentials.from_service_account_file(
                ruta_credenciales, scopes=["https://www.googleapis.com/auth/calendar"])
            servicio = build("calendar", "v3", credentials=cred, cache_discovery=False)
        self.srv = servicio

    def _cal(self, suc):
        try:
            return self.calendarios[suc]
        except KeyError:
            raise ErrorCalendario(f"La sucursal {SUCURSALES.get(suc, suc)} no tiene calendario configurado.") from None

    def _ejecutar(self, solicitud):
        try:
            return solicitud.execute()
        except Exception as e:                   # noqa: BLE001  (HttpError, red, credenciales)
            estado = getattr(getattr(e, "resp", None), "status", None)
            if estado in (404, 410):
                return None
            raise ErrorCalendario(f"Google Calendar falló: {type(e).__name__}: {str(e)[:150]}") from e

    def ocupados(self, suc, desde, hasta):
        cal = self._cal(suc)
        r = self._ejecutar(self.srv.freebusy().query(body={
            "timeMin": desde.isoformat(), "timeMax": hasta.isoformat(), "timeZone": ZONA, "items": [{"id": cal}]}))
        info = (r or {}).get("calendars", {}).get(cal, {})
        if info.get("errors"):
            raise ErrorCalendario(f"Google Calendar no pudo leer el calendario: {info['errors']}")
        from datetime import datetime
        f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(GT)   # noqa: E731
        return [(f(b["start"]), f(b["end"])) for b in info.get("busy", [])]

    def crear_evento(self, suc, cita_id, titulo, inicio, fin):
        cuerpo = {"summary": titulo,
                  "start": {"dateTime": inicio.isoformat(), "timeZone": ZONA},
                  "end": {"dateTime": fin.isoformat(), "timeZone": ZONA},
                  "extendedProperties": {"private": {"cita_id": str(cita_id)}}}
        ev = self._ejecutar(self.srv.events().insert(calendarId=self._cal(suc), body=cuerpo))
        if not ev or "id" not in ev:
            raise ErrorCalendario("Google Calendar no devolvió el evento creado.")
        return ev["id"]

    def borrar_evento(self, suc, evento_id):
        self._ejecutar(self.srv.events().delete(calendarId=self._cal(suc), eventId=evento_id))

    def marcar_asistencia(self, suc, evento_id, asistio):
        marca = "ASISTIÓ" if asistio else "NO ASISTIÓ"
        ev = self._ejecutar(self.srv.events().get(calendarId=self._cal(suc), eventId=evento_id)) or {}
        base = ev.get("summary", "Cita").split(" [")[0]
        self._ejecutar(self.srv.events().patch(calendarId=self._cal(suc), eventId=evento_id, body={
            "summary": f"{base} [{marca}]",
            "extendedProperties": {"private": {"asistio": "true" if asistio else "false"}}}))


def desde_entorno():
    """GOOGLE_CREDENCIALES + GOOGLE_CALENDARIOS (JSON {"1": "id@group.calendar.google.com", ...}); o CALENDARIO_SIMULADO=1."""
    if os.environ.get("CALENDARIO_SIMULADO") == "1":
        return CalendarioSimulado()
    ruta, cals = os.environ.get("GOOGLE_CREDENCIALES"), os.environ.get("GOOGLE_CALENDARIOS")
    if not ruta or not cals:
        raise ErrorCalendario("Configure GOOGLE_CREDENCIALES y GOOGLE_CALENDARIOS (o CALENDARIO_SIMULADO=1 para una demostración).")
    return CalendarioGoogle(ruta, json.loads(cals))
