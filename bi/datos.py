"""Carga de datos desde cualquier base con el esquema del tutor (solo cambia la conexión)."""
import os

import pandas as pd
from sqlalchemy import create_engine, text

TABLAS = ["cliente", "venta", "detalle_venta", "producto", "sucursal", "laboratorio", "inventario",
          "abastecimiento", "promocion", "evento_sucursal", "reporte_epidemiologico"]


def cargar(db_url=None, esquema="farmacia"):
    url = db_url or os.environ["DB_URL"]
    motor = create_engine(url, connect_args={"options": "-c client_encoding=utf8"} if "psycopg2" in url else {})
    with motor.connect() as c:
        return {t: pd.read_sql(text(f"SELECT * FROM {esquema}.{t}"), c) for t in TABLAS}


def ventas_semanales(d):
    """Una fila por línea de venta con la semana (lunes) y el monto; solo semanas completas."""
    v = d["venta"].assign(fecha=lambda x: pd.to_datetime(x["fecha"]))
    x = d["detalle_venta"].merge(v[["venta_id", "fecha", "sucursal_id"]], on="venta_id")
    x = x.merge(d["producto"][["producto_id", "nombre", "principio_activo", "categoria", "laboratorio_id"]], on="producto_id")
    x = x.merge(d["sucursal"][["sucursal_id", "region"]], on="sucursal_id", how="left")
    x["monto"] = x["cantidad"] * x["precio_unitario"] * (1 - x["descuento"] / 100)
    x["semana"] = x["fecha"].dt.to_period("W").dt.start_time
    ini, fin = v["fecha"].min().normalize(), v["fecha"].max().normalize()
    completas = (x["semana"] >= ini) & (x["semana"] + pd.Timedelta(days=6) <= fin)
    return x[completas].copy()
