"""Limpieza reutilizable. Uso: python -m bi.limpieza <carpeta_entrada> <carpeta_salida>
No contiene nombres, fechas ni valores de los datos de práctica."""
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

TABLAS = ["producto", "cliente", "sucursal", "venta", "detalle_venta"]
FORMATOS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M",
            "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%y"]
CANTIDAD_MAX = 100   # regla de negocio: más unidades en una línea es un error
FACTOR = 10          # un precio 10 veces mayor o menor que el normal es un error


def texto(s):
    if pd.isna(s):
        return None
    return re.sub(r"\s+", " ", str(s)).strip() or None


def clave(s):
    """Forma comparable: sin tildes, mayúsculas, puntos ni sufijos legales."""
    s = unicodedata.normalize("NFKD", texto(s) or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\b(s\.? ?a\.?|inc\.?|ltda\.?)(?=\W|$)", "", s).strip(" .,")


def unificar(serie):
    """Para cada clave elige una escritura: la que no esté en mayúsculas y sea más corta."""
    grupos = {}
    for v in serie.dropna():
        grupos.setdefault(clave(v), set()).add(texto(v))
    elegido = {k: min(v, key=lambda x: (x.isupper(), len(x), x)) for k, v in grupos.items()}
    return serie.map(lambda v: elegido.get(clave(v)) if pd.notna(v) else None)


def booleano(v):
    return {"1": True, "true": True, "si": True, "0": False, "false": False, "no": False}.get(clave(v))


def genero(v):
    k = clave(v)
    return {"f": "F", "femenino": "F", "mujer": "F", "m": "M", "masculino": "M",
            "hombre": "M", "o": "O"}.get(k)


def fecha(v, nacimiento=False, maximo=None):
    """Devuelve NaT si el formato no existe o la fecha es imposible."""
    s, maximo = texto(v), maximo or datetime.now()
    for f in FORMATOS:
        try:
            d = datetime.strptime(s or "", f)
        except ValueError:
            continue
        if nacimiento and d > maximo:
            d = d.replace(year=d.year - 100)
        return d if 1900 <= d.year and d <= maximo else pd.NaT
    return pd.NaT


def limpiar(tablas, maximo=None):
    t = {n: d.copy() for n, d in tablas.items()}
    rep = {f"{n}: filas antes": len(d) for n, d in t.items()}
    rep.update({f"{n}: nulos antes": int(d.replace("", None).isna().sum().sum()) for n, d in t.items()})
    for n, d in t.items():
        for c in d.columns:
            d[c] = d[c].map(texto)
        t[n] = d.drop_duplicates().reset_index(drop=True)
        rep[f"{n}: duplicados exactos"] = len(d) - len(t[n])

    p, c, s, v, dv = (t[n] for n in TABLAS)
    for df, cols in [(p, ["producto_id", "precio_venta", "costo"]), (s, ["sucursal_id"]),
                     (c, ["cliente_id"]), (v, ["venta_id", "sucursal_id", "cliente_id", "total"]),
                     (dv, list(dv.columns))]:
        for col in cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # nombres y categorías
    for df, col in [(p, "laboratorio"), (p, "nombre"), (p, "principio_activo")]:
        nuevo = unificar(df[col])
        rep[f"{col}: nombres unificados"] = int((nuevo != df[col]).sum())
        df[col] = nuevo
    p["categoria"] = p["categoria"].str.lower()
    p["requiere_receta"] = p["requiere_receta"].map(booleano)
    c["afiliado_lealtad"] = c["afiliado_lealtad"].map(booleano)
    c["genero"] = c["genero"].map(genero)

    # fechas
    for df, col, nac in [(c, "fecha_nacimiento", True), (c, "fecha_registro", False),
                         (s, "fecha_apertura", False), (v, "fecha", False)]:
        original = df[col]
        df[col] = pd.to_datetime(original.map(lambda x: fecha(x, nac, maximo)))
        iso = original.fillna("").str.match(r"\d{4}-\d{2}-\d{2}( |$)")
        rep[f"{col}: formatos corregidos"] = int((~iso & df[col].notna()).sum())
        rep[f"{col}: fechas rechazadas"] = int((original.notna() & df[col].isna()).sum())

    # mismo id con distinta escritura (p. ej. nombre en mayúsculas): queda el primero
    repetidos = int(c["cliente_id"].duplicated().sum())
    c = c.drop_duplicates("cliente_id").copy()
    # mismo correo con distinto id: se conserva el menor y se reasignan sus ventas
    correo = c["correo"].str.lower()
    c["correo"] = correo
    primero = c.groupby(correo)["cliente_id"].transform("min")
    mapa = {a: b for a, b in zip(c["cliente_id"], primero) if pd.notna(b) and a != b}
    v["cliente_id"] = v["cliente_id"].replace(mapa)
    c = c[~c["cliente_id"].isin(mapa)]
    rep["cliente: duplicados lógicos"] = len(mapa) + repetidos

    # precios de línea atípicos -> mediana del producto
    base = dv[dv["precio_unitario"] > 0].groupby("producto_id")["precio_unitario"].median()
    normal = dv["producto_id"].map(base)
    malo = ~(dv["precio_unitario"] > 0) | (dv["precio_unitario"] > normal * FACTOR) | (dv["precio_unitario"] < normal / FACTOR)
    dv.loc[malo, "precio_unitario"] = normal[malo]
    rep["detalle_venta: precios corregidos"] = int(malo.sum())

    # catálogo: precio <= 0 o desproporcionado respecto al costo -> precio real de venta
    precio = p["producto_id"].map(base)
    malo_p = ~(p["precio_venta"] > 0) | (p["precio_venta"] > p["costo"] * FACTOR)
    p.loc[malo_p, "precio_venta"] = precio[malo_p].fillna(p["precio_venta"][malo_p])
    rep["producto: precios corregidos"] = int(malo_p.sum())

    # cantidades imposibles: se recuperan del total de la venta; si no, mediana del producto
    mala = ~dv["cantidad"].between(1, CANTIDAD_MAX)
    neto = dv["precio_unitario"] * (1 - dv["descuento"] / 100)
    buenas = (dv["cantidad"] * neto).where(~mala, 0).groupby(dv["venta_id"]).sum()
    total = v.drop_duplicates("venta_id").set_index("venta_id")["total"]
    n_malas = mala.groupby(dv["venta_id"]).sum()
    q = (dv["venta_id"].map(total) - dv["venta_id"].map(buenas)) / neto
    sirve = mala & dv["venta_id"].map(n_malas).eq(1) & q.between(0.99, CANTIDAD_MAX) & ((q - q.round()).abs() < 0.01)
    mediana = dv[~mala].groupby("producto_id")["cantidad"].median().round()
    dv.loc[sirve, "cantidad"] = q[sirve].round()
    dv.loc[mala & ~sirve, "cantidad"] = dv["producto_id"].map(mediana).fillna(1)
    rep["detalle_venta: cantidades desde el total"] = int(sirve.sum())
    rep["detalle_venta: cantidades imputadas"] = int((mala & ~sirve).sum())

    # ventas sin fecha válida no sirven para series de tiempo
    v = v[v["fecha"].notna()]

    # duplicados lógicos: misma fecha, sucursal, cliente y canasta con distinto id
    canasta = dv.groupby("venta_id")[["producto_id", "cantidad"]].apply(
        lambda g: str(sorted(map(tuple, g.values.tolist()))))
    llave = v.assign(canasta=v["venta_id"].map(canasta))
    dup = llave.duplicated(["fecha", "sucursal_id", "cliente_id", "canasta"]) | llave.duplicated("venta_id")
    v = v[~dup].copy()
    rep["venta: duplicados lógicos"] = int(dup.sum())

    # totales nulos -> se calculan desde el detalle
    calc = (dv["cantidad"] * dv["precio_unitario"] * (1 - dv["descuento"] / 100)).groupby(dv["venta_id"]).sum().round(2)
    faltan = v["total"].isna()
    v.loc[faltan, "total"] = v["venta_id"].map(calc)[faltan]
    rep["venta: totales calculados"] = int(faltan.sum())
    antes = len(dv)
    dv = dv[dv["venta_id"].isin(v["venta_id"])]
    rep["detalle_venta: líneas sin venta válida"] = antes - len(dv)
    # sucursal y cliente vacíos se conservan como nulos: no se inventan
    rep["venta: sin sucursal (se conservan)"] = int(v["sucursal_id"].isna().sum())

    out = dict(zip(TABLAS, [p, c, s, v, dv]))
    for n, d in out.items():
        for col in d.columns:
            if col.endswith("_id") or col == "cantidad":
                d = d.assign(**{col: d[col].astype("Int64")})
        out[n] = d.reset_index(drop=True)
        rep[f"{n}: filas después"] = len(d)
        rep[f"{n}: nulos después"] = int(d.isna().sum().sum())
    return out, rep


def main(entrada, salida):
    tablas = {n: pd.read_csv(Path(entrada) / f"{n}.csv", dtype=str) for n in TABLAS}
    limpias, rep = limpiar(tablas)
    Path(salida).mkdir(parents=True, exist_ok=True)
    for n, d in limpias.items():
        d.to_csv(Path(salida) / f"{n}.csv", index=False)
    filas = "\n".join(f"| {k} | {x} |" for k, x in sorted(rep.items()))
    decisiones = """
## Decisiones
- Duplicados: exactos se eliminan; lógicos de venta (misma fecha, sucursal, cliente y canasta) y de cliente (mismo correo) conservan uno.
- Precios atípicos (<= 0, o 10 veces lo normal): se corrigen con la mediana de las ventas del producto.
- Cantidades fuera de 1 a 100: se recuperan del total de la venta; si no es posible, mediana del producto.
- Totales nulos: se calculan desde el detalle.
- Fechas: se unifican (día/mes/año); las imposibles se rechazan.
- Sucursal, cliente, correo y municipio vacíos: se dejan nulos para no inventar datos.
"""
    Path(salida, "reporte_limpieza.md").write_text(
        f"# Reporte de limpieza\n\n| Medida | Valor |\n|---|---|\n{filas}\n{decisiones}", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])
