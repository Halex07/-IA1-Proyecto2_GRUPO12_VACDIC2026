"""Casos de uso de Citas. Valida, consulta la base (con seguridad por filas) y Google Calendar."""
from datetime import datetime, time, timedelta

import psycopg
from psycopg import errors as pgerr

from . import reglas as r
from .calendario import ErrorCalendario
from .reglas import EntradaInvalida


class ErrorCitas(RuntimeError):
    """Fallo de infraestructura (base de datos)."""


class ServicioCitas:
    def __init__(self, db, calendario, reloj=r.ahora):
        self.db, self.cal, self.reloj = db, calendario, reloj

    # ---------------------------------------------------------------- helpers
    def _servicios(self, cur):
        cur.execute("SELECT id, nombre, duracion_min FROM servicio ORDER BY id")
        return cur.fetchall()

    def _resolver_servicio(self, cur, texto):
        todos = self._servicios(cur)
        n = r.normalizar(texto)
        for sid, nombre, dur in todos:
            if n in (str(sid), r.normalizar(nombre)):
                return sid, nombre, dur
        for sid, nombre, dur in todos:                  # "vacuna" -> Vacunación
            if n and (n[:5] == r.normalizar(nombre)[:5]):
                return sid, nombre, dur
        raise EntradaInvalida(f"Servicio inexistente: '{texto}'. Opciones: " + ", ".join(s[1] for s in todos) + ".")

    def _horario(self, cur, servicio_id, suc, dia):
        cur.execute("SELECT abre, cierra FROM horario_atencion WHERE servicio_id=%s AND sucursal_id=%s AND dia_semana=%s",
                    (servicio_id, suc, dia.isoweekday()))
        return cur.fetchone()

    def _ocupados(self, cur, suc, desde, hasta):
        """Espacios ocupados en la base (todas las citas de la sucursal, sin revelar de quién) y en Google."""
        cur.execute("SELECT inicio, fin FROM ocupados(%s, %s, %s)", (suc, desde, hasta))
        db = [(a.astimezone(r.GT), b.astimezone(r.GT)) for a, b in cur.fetchall()]
        return db + list(self.cal.ocupados(suc, desde, hasta))

    def _fila(self, cur, cita_id):
        cur.execute("SELECT c.id, c.cliente_id, c.servicio_id, s.nombre, c.sucursal_id, c.inicio, c.fin, c.estado, "
                    "c.asistencia, c.google_event_id FROM cita c JOIN servicio s ON s.id = c.servicio_id WHERE c.id = %s",
                    (cita_id,))
        return cur.fetchone()

    @staticmethod
    def _cita(f):
        return {"cita_id": f[0], "cliente_id": f[1], "servicio": f[3], "sucursal": r.SUCURSALES[f[4]],
                "fecha": f[5].astimezone(r.GT).strftime("%Y-%m-%d"), "dia": r.DIAS[f[5].astimezone(r.GT).isoweekday()],
                "hora_inicio": r.hhmm(f[5]), "hora_fin": r.hhmm(f[6]), "estado": f[7], "asistencia": f[8]}

    @staticmethod
    def _id_cita(valor):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise EntradaInvalida("El número de cita debe ser un entero positivo.")
        return valor

    # ------------------------------------------------------------------ tools
    def listar_servicios(self, usuario):
        with self.db.transaccion(usuario) as cur:
            salida = []
            for sid, nombre, dur in self._servicios(cur):
                cur.execute("SELECT sucursal_id, dia_semana, abre, cierra FROM horario_atencion WHERE servicio_id=%s "
                            "ORDER BY sucursal_id, dia_semana", (sid,))
                por_suc = {}
                for suc, dia, abre, cierra in cur.fetchall():
                    por_suc.setdefault(suc, []).append({"dia": r.DIAS[dia], "desde": abre.strftime("%H:%M"),
                                                        "hasta": cierra.strftime("%H:%M")})
                salida.append({"servicio": nombre, "duracion_min": dur,
                               "sucursales": [{"sucursal": r.SUCURSALES[s], "horario": h} for s, h in por_suc.items()]})
        return {"servicios": salida}

    def consultar_disponibilidad(self, usuario, servicio, sucursal, fecha):
        suc, dia, ahora = r.sucursal_id(sucursal), r.parsear_fecha(fecha), self.reloj()
        if dia < ahora.date():
            raise EntradaInvalida("Esa fecha ya pasó: elija hoy o una fecha futura.")
        if dia > ahora.date() + timedelta(days=r.DIAS_MAX_ANTICIPACION):
            raise EntradaInvalida(f"Solo se agenda con un máximo de {r.DIAS_MAX_ANTICIPACION} días de anticipación.")
        with self.db.transaccion(usuario) as cur:
            sid, nombre, dur = self._resolver_servicio(cur, servicio)
            h = self._horario(cur, sid, suc, dia)
            base = {"servicio": nombre, "sucursal": r.SUCURSALES[suc], "fecha": dia.isoformat(),
                    "dia": r.DIAS[dia.isoweekday()], "duracion_min": dur}
            if h is None:
                cur.execute("SELECT 1 FROM horario_atencion WHERE servicio_id=%s AND sucursal_id=%s", (sid, suc))
                motivo = (f"{nombre} no se ofrece los {r.DIAS[dia.isoweekday()]} en {r.SUCURSALES[suc]}."
                          if cur.fetchone() else f"{nombre} no se ofrece en {r.SUCURSALES[suc]}.")
                return {**base, "horario": None, "espacios_libres": [], "mensaje": motivo}
            abre, cierra = h
            desde, hasta = datetime.combine(dia, abre, r.GT), datetime.combine(dia, cierra, r.GT)
            libres = r.espacios_libres(dia, abre, cierra, dur, self._ocupados(cur, suc, desde, hasta), ahora)
        return {**base, "horario": f"{abre:%H:%M}-{cierra:%H:%M}", "espacios_libres": [x.strftime("%H:%M") for x in libres],
                "mensaje": (f"Hay {len(libres)} espacio(s) libre(s)." if libres else "No quedan espacios libres ese día.")}

    def agendar_cita(self, usuario, servicio, sucursal, inicio, cliente_id=None):
        rol = usuario["rol"]
        if rol == "cliente":
            cliente = usuario["cliente_id"]               # SIEMPRE el del token: cualquier otro valor se ignora
        elif rol == "farmaceutico":
            if isinstance(cliente_id, bool) or not isinstance(cliente_id, int) or cliente_id <= 0:
                raise EntradaInvalida("Indique el cliente_id (entero positivo) para quien agenda.")
            cliente = cliente_id
        else:
            raise EntradaInvalida("Su rol no puede agendar citas.")
        suc, ini, ahora = r.sucursal_id(sucursal), r.parsear_inicio(inicio), self.reloj()
        if rol == "farmaceutico" and suc != usuario["sucursal_id"]:
            raise EntradaInvalida(f"Solo puede agendar en su sucursal ({r.SUCURSALES[usuario['sucursal_id']]}).")
        r.validar_futuro(ini, ahora)
        evento = None
        try:
            with self.db.transaccion(usuario) as cur:
                sid, nombre, dur = self._resolver_servicio(cur, servicio)
                h = self._horario(cur, sid, suc, ini.date())
                if h is None:
                    raise EntradaInvalida(f"{nombre} no se ofrece ese día en {r.SUCURSALES[suc]}. "
                                          "Use consultar_disponibilidad para ver los días y horarios.")
                abre, cierra = h
                fin = ini + timedelta(minutes=dur)
                validos = list(r.inicios_posibles(ini.date(), abre, cierra, dur))
                if ini not in validos:
                    raise EntradaInvalida(f"Horario fuera de atención o no alineado: {nombre} se atiende de {abre:%H:%M} a "
                                          f"{cierra:%H:%M}, con inicios cada {dur} minutos desde la apertura.")
                if r.se_traslapa(ini, fin, self._ocupados(cur, suc, ini, fin)):      # verifica de nuevo la disponibilidad
                    raise EntradaInvalida("Ese espacio ya está ocupado. Consulte la disponibilidad y elija otro.")
                try:
                    cur.execute("INSERT INTO cita (cliente_id, servicio_id, sucursal_id, inicio, fin) "
                                "VALUES (%s, %s, %s, %s, %s) RETURNING id", (cliente, sid, suc, ini, fin))
                except pgerr.ExclusionViolation:
                    raise EntradaInvalida("Ese espacio acaba de ser tomado por otra cita. Elija otro horario.") from None
                except pgerr.InsufficientPrivilege:
                    raise EntradaInvalida("No tiene permiso para agendar esa cita.") from None
                cita_id = cur.fetchone()[0]
                evento = self.cal.crear_evento(suc, cita_id, f"{nombre} · cliente {cliente} · cita {cita_id}", ini, fin)
                cur.execute("UPDATE cita SET google_event_id = %s WHERE id = %s", (evento, cita_id))
        except BaseException:
            if evento:                                    # la transacción se revirtió: no dejar el evento huérfano
                try:
                    self.cal.borrar_evento(suc, evento)
                except Exception:                         # noqa: BLE001
                    pass
            raise
        return {"cita_id": cita_id, "servicio": nombre, "sucursal": r.SUCURSALES[suc], "fecha": ini.strftime("%Y-%m-%d"),
                "hora_inicio": r.hhmm(ini), "hora_fin": r.hhmm(fin), "estado": "agendada",
                "mensaje": f"Cita {cita_id} agendada: {nombre} en {r.SUCURSALES[suc]}, {ini:%Y-%m-%d} a las {r.hhmm(ini)}."}

    def mis_citas(self, usuario):
        with self.db.transaccion(usuario) as cur:
            cur.execute("SELECT c.id, c.cliente_id, c.servicio_id, s.nombre, c.sucursal_id, c.inicio, c.fin, c.estado, "
                        "c.asistencia FROM cita c JOIN servicio s ON s.id = c.servicio_id "
                        "WHERE c.inicio >= %s AND c.estado = 'agendada' ORDER BY c.inicio", (self.reloj(),))
            citas = [self._cita(f) for f in cur.fetchall()]
        for c in citas:
            c.pop("cliente_id", None)
        return {"citas": citas, "mensaje": f"Tiene {len(citas)} cita(s) futura(s)." if citas else "No tiene citas futuras."}

    def cancelar_cita(self, usuario, cita_id):
        cita_id, ahora = self._id_cita(cita_id), self.reloj()
        with self.db.transaccion(usuario) as cur:
            f = self._fila(cur, cita_id)                  # la seguridad por filas oculta las citas ajenas
            if f is None:
                raise EntradaInvalida(f"No existe una cita {cita_id} que usted pueda cancelar.")
            if f[7] == "cancelada":
                raise EntradaInvalida(f"La cita {cita_id} ya estaba cancelada.")
            if r.fuera_de_plazo(f[5], ahora):
                raise EntradaInvalida(f"Fuera del plazo: solo se puede cancelar hasta {r.PLAZO_CANCELACION_HORAS} horas antes de la cita.")
            cur.execute("UPDATE cita SET estado = 'cancelada' WHERE id = %s", (cita_id,))
            if cur.rowcount != 1:
                raise EntradaInvalida(f"No existe una cita {cita_id} que usted pueda cancelar.")
            if f[9]:
                self.cal.borrar_evento(f[4], f[9])        # si Google falla, la transacción se revierte
        return {"cita_id": cita_id, "estado": "cancelada", "mensaje": f"Cita {cita_id} cancelada."}

    def agenda_sucursal(self, usuario, sucursal, fecha):
        suc, dia = r.sucursal_id(sucursal), r.parsear_fecha(fecha)
        if usuario["rol"] == "farmaceutico" and suc != usuario["sucursal_id"]:
            raise EntradaInvalida(f"Solo puede ver la agenda de su sucursal ({r.SUCURSALES[usuario['sucursal_id']]}).")
        d0 = datetime.combine(dia, time(0), r.GT)
        with self.db.transaccion(usuario) as cur:
            cur.execute("SELECT c.id, c.cliente_id, c.servicio_id, s.nombre, c.sucursal_id, c.inicio, c.fin, c.estado, "
                        "c.asistencia FROM cita c JOIN servicio s ON s.id = c.servicio_id "
                        "WHERE c.sucursal_id = %s AND c.inicio >= %s AND c.inicio < %s ORDER BY c.inicio",
                        (suc, d0, d0 + timedelta(days=1)))
            citas = [self._cita(f) for f in cur.fetchall()]
        act = [c for c in citas if c["estado"] == "agendada"]
        return {"sucursal": r.SUCURSALES[suc], "fecha": dia.isoformat(), "dia": r.DIAS[dia.isoweekday()], "citas": citas,
                "resumen": {"agendadas": len(act), "canceladas": len(citas) - len(act),
                            "asistieron": sum(1 for c in act if c["asistencia"] is True),
                            "no_asistieron": sum(1 for c in act if c["asistencia"] is False),
                            "sin_registrar": sum(1 for c in act if c["asistencia"] is None)}}

    def registrar_asistencia(self, usuario, cita_id, asistio):
        cita_id, ahora = self._id_cita(cita_id), self.reloj()
        if not isinstance(asistio, bool):
            raise EntradaInvalida("'asistio' debe ser verdadero o falso.")
        with self.db.transaccion(usuario) as cur:
            f = self._fila(cur, cita_id)
            if f is None:
                raise EntradaInvalida(f"No existe una cita {cita_id} en su sucursal.")
            if f[7] != "agendada":
                raise EntradaInvalida("Solo se registra asistencia de citas agendadas.")
            if f[5] > ahora:
                raise EntradaInvalida("La cita aún no ocurre: no se puede registrar asistencia.")
            cur.execute("UPDATE cita SET asistencia = %s WHERE id = %s", (asistio, cita_id))
            if cur.rowcount != 1:
                raise EntradaInvalida(f"No existe una cita {cita_id} en su sucursal.")
            if f[9]:
                self.cal.marcar_asistencia(f[4], f[9], asistio)
        return {"cita_id": cita_id, "asistio": asistio,
                "mensaje": f"Cita {cita_id}: {'asistió' if asistio else 'no asistió'}."}


def errores_de_infraestructura():
    return (psycopg.OperationalError, psycopg.errors.InsufficientPrivilege, ErrorCalendario)
