import numpy as np
import pandas as pd

from bi import pronostico, quiebres


def serie_con_caida():
    idx = pd.date_range("2025-01-06", periods=60, freq="W-MON")
    y = np.random.default_rng(0).poisson(10, 60).astype(float)
    y[30:36] = 0
    return pd.DataFrame({"a": y}, index=idx)


def test_detecta_caida():
    e = quiebres.detectar(serie_con_caida())
    assert len(e) == 1 and e.iloc[0]["signo"] == "baja"
    assert e.iloc[0]["inicio"] == serie_con_caida().index[30]


def test_serie_estable_sin_quiebres():
    s = pd.DataFrame({"a": np.random.default_rng(1).poisson(10, 80)}, index=pd.date_range("2025-01-06", periods=80, freq="W-MON"))
    assert len(quiebres.detectar(s)) == 0


def test_variables_sin_futuro():
    """Ningún rezago puede ser menor que el horizonte: el valor de la semana t no entra en su propia fila."""
    d = {"producto": pd.DataFrame({"producto_id": [1], "principio_activo": ["a"], "categoria": ["c"]}),
         "sucursal": pd.DataFrame({"sucursal_id": [1], "region": ["r"]}),
         "promocion": pd.DataFrame(columns=["producto_id", "categoria", "sucursal_id", "fecha_inicio", "fecha_fin", "descuento_pct"]),
         "evento_sucursal": pd.DataFrame(columns=["sucursal_id", "tipo", "fecha_inicio", "fecha_fin"]),
         "abastecimiento": pd.DataFrame(columns=["producto_id", "estado", "fecha_pedido", "fecha_entrega"]),
         "reporte_epidemiologico": pd.DataFrame({"region": ["r"] * 3, "semana_inicio": pd.date_range("2025-01-06", periods=3, freq="W-MON"), "casos_ira": [1, 2, 3]})}
    x = pd.DataFrame({"semana": pd.date_range("2025-01-06", periods=20, freq="W-MON"), "producto_id": 1, "sucursal_id": 1, "cantidad": np.arange(20)})
    p = pronostico.panel(x, d)
    fila = p[p["semana"] == pd.Timestamp("2025-01-06") + pd.Timedelta(weeks=10)].iloc[0]
    assert fila["lag4"] == 6 and fila["media4"] == np.mean([6, 5, 4, 3])
