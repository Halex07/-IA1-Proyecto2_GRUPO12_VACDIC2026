"""Conexión a la base de Citas con el usuario robotin_citas (no es dueño ni superusuario).
Al inicio de CADA transacción se fijan, con SET LOCAL, el rol y el cliente/sucursal que vienen del token;
las políticas de seguridad por filas (db/citas.sql) hacen el resto."""
import os
from contextlib import contextmanager

import psycopg


class BaseCitas:
    def __init__(self, dsn=None):
        self.dsn = dsn or os.environ.get("CITAS_DB_URL")
        if not self.dsn:
            raise RuntimeError("Falta CITAS_DB_URL (postgresql://robotin_citas:...@localhost:5434/citas)")

    @contextmanager
    def transaccion(self, usuario):
        """`usuario` = datos del token (rol, cliente_id, sucursal_id). Devuelve un cursor dentro de una transacción."""
        with psycopg.connect(self.dsn, connect_timeout=5) as conn:
            with conn.transaction():
                cur = conn.cursor()
                cur.execute(
                    "SELECT set_config('app.rol', %s, true), set_config('app.cliente_id', %s, true), "
                    "set_config('app.sucursal_id', %s, true)",
                    (usuario["rol"], _txt(usuario.get("cliente_id")), _txt(usuario.get("sucursal_id"))))
                yield cur


def _txt(v):
    return "" if v is None else str(int(v))
