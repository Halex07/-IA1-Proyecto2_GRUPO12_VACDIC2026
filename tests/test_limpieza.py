import pandas as pd

from bi.limpieza import booleano, fecha, genero, limpiar, unificar


def datos():
    f = lambda **k: pd.DataFrame(k, dtype=str)
    return {
        "producto": f(producto_id=[1], nombre=["A"], principio_activo=["a"], laboratorio=["X"],
                      categoria=["C"], precio_venta=[0], costo=[5], requiere_receta=["no"]),
        "cliente": f(cliente_id=[1, 2], correo=["a@x", "A@x"], genero=["mujer", "F"],
                     afiliado_lealtad=["1", "0"], fecha_nacimiento=["09-03-91"] * 2,
                     fecha_registro=["2025-01-01"] * 2),
        "sucursal": f(sucursal_id=[1], fecha_apertura=["2015-01-01"]),
        "venta": f(venta_id=[1, 2, 3], fecha=["2025-02-01 10:00:00", "01/02/2025 10:00", "2025-02-02 10:00:00"],
                   sucursal_id=[1, 1, 1], cliente_id=[1, 2, 1], total=[20, 20, None]),
        "detalle_venta": f(detalle_id=[1, 2, 3], venta_id=[1, 2, 3], producto_id=[1, 1, 1],
                           cantidad=[2, 2, 999], precio_unitario=[10, 10, 10], descuento=[0, 0, 0]),
    }


def test_nombres():
    assert unificar(pd.Series(["Bayer", "BAYER S.A.", "bayer "])).nunique() == 1


def test_valores():
    assert booleano("Sí") is True and genero("hombre") == "M"


def test_fechas():
    assert fecha("31/02/2025") is pd.NaT and fecha("2999-01-01") is pd.NaT
    assert fecha("16/10/1952").month == 10


def test_duplicados_atipicos_y_totales():
    out, rep = limpiar(datos())
    assert rep["venta: duplicados lógicos"] == 1 and rep["cliente: duplicados lógicos"] == 1
    assert out["producto"]["precio_venta"][0] == 10
    assert out["detalle_venta"]["cantidad"].max() == 2
    assert out["venta"]["total"].notna().all()


def test_no_altera_datos_limpios():
    limpias, _ = limpiar(datos())
    texto = {n: d.astype(str).replace({"<NA>": None, "NaT": None, "nan": None}) for n, d in limpias.items()}
    otra, _ = limpiar(texto)
    for n in limpias:
        assert len(otra[n]) == len(limpias[n])
