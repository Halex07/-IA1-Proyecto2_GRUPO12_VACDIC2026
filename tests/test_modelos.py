import numpy as np
import pandas as pd

from bi import abandono, reglas


def datos():
    ini = pd.Timestamp("2025-01-01")
    filas = []
    # clientes 1..4: compran cada 10 días siempre; cliente 5: deja de comprar pronto
    for c in range(1, 6):
        fin = 60 if c == 5 else 400
        for k, dia in enumerate(range(0, fin, 10)):
            filas.append((len(filas) + 1, ini + pd.Timedelta(days=dia, hours=10), 1, c))
    v = pd.DataFrame(filas, columns=["venta_id", "fecha", "sucursal_id", "cliente_id"])
    dv = pd.DataFrame({"venta_id": v["venta_id"], "producto_id": 1, "cantidad": 1, "precio_unitario": 10.0, "descuento": 0.0})
    return {"venta": v, "detalle_venta": dv, "producto": pd.DataFrame({"producto_id": [1], "categoria": ["c"], "costo": [4.0]}),
            "cliente": pd.DataFrame({"cliente_id": range(1, 6), "afiliado_lealtad": False}), "sucursal": pd.DataFrame({"sucursal_id": [1]})}


def test_variables_no_usan_el_futuro():
    d = datos()
    x = abandono.lineas(d)
    corte = pd.Timestamp("2025-06-01")
    f1 = abandono.variables(x, d, corte)
    futuro = x[x["fecha"] >= corte]
    # si se borra todo lo posterior al corte, las variables no cambian
    f2 = abandono.variables(x[x["fecha"] < corte], d, corte)
    pd.testing.assert_frame_equal(f1, f2)
    assert len(futuro) > 0


def test_etiqueta_solo_mira_los_dias_siguientes():
    x = abandono.lineas(datos())
    y = abandono.etiqueta(x, [1, 5], pd.Timestamp("2025-06-01"))
    assert y[1] == 0 and y[5] == 1


def test_reglas_lift_mayor_a_uno():
    cestas = [["a", "b"]] * 20 + [["c"]] * 40 + [["d"]] * 40
    r = reglas.minar(cestas, 0.05, 0.5)
    assert len(r) == 2 and (r["lift"] > 1).all()
    assert reglas.recomendar(r, "a") == ["b"]


def test_recomendador_respeta_vetados():
    cestas = [["a", "b"]] * 20 + [["c"]] * 40
    r = reglas.minar(cestas, 0.05, 0.5)
    assert reglas.recomendar(r, "a", vetados={"b"}) == []
