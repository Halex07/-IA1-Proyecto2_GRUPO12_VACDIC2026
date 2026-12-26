"""Pronóstico de demanda a 4 semanas por producto y sucursal, con validación temporal."""
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import PoissonRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZONTE = 4  # semanas; todas las variables de pasado usan rezago >= HORIZONTE
MODELOS = {
    "ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
    "poisson": lambda: make_pipeline(StandardScaler(), PoissonRegressor(alpha=1.0, max_iter=500)),
    "bosque": lambda: RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=0, n_jobs=-1),
    "boosting": lambda: GradientBoostingRegressor(random_state=0),
}


def panel(x, d, hasta=None):
    """Tabla semana x producto x sucursal con las variables derivadas de los quiebres."""
    semanas = pd.date_range(x["semana"].min(), x["semana"].max() + pd.Timedelta(weeks=HORIZONTE), freq="W-MON")
    prod, suc = d["producto"]["producto_id"], d["sucursal"]["sucursal_id"]
    p = pd.MultiIndex.from_product([semanas, prod, suc], names=["semana", "producto_id", "sucursal_id"]).to_frame(index=False)
    u = x.groupby(["semana", "producto_id", "sucursal_id"])["cantidad"].sum().rename("y").reset_index()
    p = p.merge(u, how="left").fillna({"y": 0})
    p.loc[p["semana"] > x["semana"].max(), "y"] = np.nan
    info = d["producto"][["producto_id", "principio_activo", "categoria"]]
    p = p.merge(info).merge(d["sucursal"][["sucursal_id", "region"]])
    fin = p["semana"] + pd.Timedelta(days=6)

    # promoción vigente (conocida de antemano): descuento por producto o categoría y sucursal
    p["descuento_promo"] = 0.0
    for _, r in d["promocion"].iterrows():
        m = (p["semana"] <= pd.to_datetime(r["fecha_fin"])) & (fin >= pd.to_datetime(r["fecha_inicio"]))
        m &= (p["producto_id"] == r["producto_id"]) if pd.notna(r["producto_id"]) else (p["categoria"] == r["categoria"])
        if pd.notna(r["sucursal_id"]):
            m &= p["sucursal_id"] == r["sucursal_id"]
        p.loc[m, "descuento_promo"] = np.maximum(p.loc[m, "descuento_promo"], r["descuento_pct"])
    p["promo"] = (p["descuento_promo"] > 0).astype(int)

    # sucursal abierta (eventos con fechas conocidas)
    p["sucursal_abierta"] = 1
    for _, r in d["evento_sucursal"].iterrows():
        if r["tipo"] in ("cierre_temporal", "remodelacion"):
            fin_ev = pd.to_datetime(r["fecha_fin"]) if pd.notna(r["fecha_fin"]) else pd.Timestamp.max
            m = (p["sucursal_id"] == r["sucursal_id"]) & (p["semana"] <= fin_ev) & (fin >= pd.to_datetime(r["fecha_inicio"]))
            p.loc[m, "sucursal_abierta"] = 0

    # disponibilidad de la marca: pedidos no surtidos del producto o de su mismo principio activo
    ab = d["abastecimiento"].merge(d["producto"][["producto_id", "principio_activo"]])
    falla = ab[ab["estado"] != "entregado"]
    p["desabasto"] = 0
    for _, r in falla.iterrows():
        f0 = pd.to_datetime(r["fecha_pedido"])
        f1 = pd.to_datetime(r["fecha_entrega"]) if pd.notna(r["fecha_entrega"]) else f0 + pd.Timedelta(days=28)
        m = (p["producto_id"] == r["producto_id"]) & (p["semana"] <= f1) & (fin >= f0)
        p.loc[m, "desabasto"] = 1
        h = (p["principio_activo"] == r["principio_activo"]) & (p["producto_id"] != r["producto_id"]) & (p["semana"] <= f1) & (fin >= f0)
        p.loc[h, "desabasto"] = -1   # el genérico recibe la demanda de la marca

    # casos respiratorios de la región con rezago del horizonte
    e = d["reporte_epidemiologico"].assign(semana=lambda t: pd.to_datetime(t["semana_inicio"]) + pd.Timedelta(weeks=HORIZONTE))
    p = p.merge(e[["region", "semana", "casos_ira"]], how="left")
    p["casos_ira"] = p.groupby("region")["casos_ira"].transform(lambda s: s.ffill().bfill())

    p = p.sort_values(["producto_id", "sucursal_id", "semana"]).reset_index(drop=True)
    g = p.groupby(["producto_id", "sucursal_id"])["y"]
    for k in range(HORIZONTE, HORIZONTE + 4):
        p[f"lag{k}"] = g.shift(k)
    p["media4"] = p[[f"lag{k}" for k in range(HORIZONTE, HORIZONTE + 4)]].mean(axis=1)
    p["media12"] = g.transform(lambda s: s.shift(HORIZONTE).rolling(12, min_periods=4).mean())
    p["semana_anio"] = p["semana"].dt.isocalendar().week.astype(int)
    p["seno"], p["coseno"] = np.sin(2 * np.pi * p["semana_anio"] / 52), np.cos(2 * np.pi * p["semana_anio"] / 52)
    p["tendencia"] = (p["semana"] - p["semana"].min()).dt.days / 7
    return pd.get_dummies(p, columns=["categoria"], dtype=int)


def columnas(p):
    ex = {"semana", "y", "region", "principio_activo"}
    return [c for c in p.columns if c not in ex]


def evaluar(p, semanas_prueba=8, modelos=None):
    """Entrena con el pasado y prueba con las últimas semanas con dato real (nunca partición aleatoria)."""
    hist = p.dropna(subset=["y", "lag4", "media12"])
    corte = hist["semana"].max() - pd.Timedelta(weeks=semanas_prueba - 1)
    tr, te = hist[hist["semana"] < corte - pd.Timedelta(weeks=HORIZONTE)], hist[hist["semana"] >= corte]
    cols, res, preds = columnas(p), [], {}
    base = te["media4"]
    res.append(("linea_base (media móvil 4 sem.)", mean_absolute_error(te["y"], base), np.sqrt(mean_squared_error(te["y"], base))))
    preds["linea_base"] = base
    for nombre in modelos or MODELOS:
        m = MODELOS[nombre]().fit(tr[cols], tr["y"])
        yhat = np.clip(m.predict(te[cols]), 0, None)
        preds[nombre] = pd.Series(yhat, index=te.index)
        res.append((nombre, mean_absolute_error(te["y"], yhat), np.sqrt(mean_squared_error(te["y"], yhat))))
    t = pd.DataFrame(res, columns=["modelo", "MAE", "RMSE"])
    t["mejora_vs_base_%"] = ((t.loc[0, "MAE"] - t["MAE"]) / t.loc[0, "MAE"] * 100).round(1)
    return t, te.assign(**{f"p_{k}": v for k, v in preds.items()}), (tr["semana"].min(), tr["semana"].max(), te["semana"].min(), te["semana"].max())


def pronosticar(p, d, modelo, z=1.65):
    """Ajusta con todo el histórico y pronostica las próximas 4 semanas; arma la tabla de compras."""
    cols = columnas(p)
    hist = p.dropna(subset=["y", "lag4", "media12"])
    m = MODELOS[modelo]().fit(hist[cols], hist["y"])
    ult = p.loc[p["y"].notna(), "semana"].max()
    fut = p[(p["semana"] > ult)].dropna(subset=["lag4", "media12"]).copy()
    fut["pronostico"] = np.clip(m.predict(fut[cols]), 0, None)
    tabla = fut.groupby(["producto_id", "sucursal_id"])["pronostico"].sum().round(1).reset_index()
    inv = d["inventario"].sort_values("fecha").groupby(["producto_id", "sucursal_id"]).tail(1)[["producto_id", "sucursal_id", "existencias"]]
    sd = p[p["y"].notna()].groupby(["producto_id", "sucursal_id"])["y"].apply(lambda s: s.tail(12).std()).rename("sd12").reset_index()
    t = tabla.merge(inv, how="left").merge(sd, how="left").fillna({"existencias": 0, "sd12": 0})
    t["stock_seguridad"] = np.ceil(z * t["sd12"] * np.sqrt(HORIZONTE))
    t["pedir"] = np.maximum(0, np.ceil(t["pronostico"] + t["stock_seguridad"] - t["existencias"])).astype(int)
    nombres = d["producto"][["producto_id", "nombre"]]
    suc = d["sucursal"][["sucursal_id", "nombre"]].rename(columns={"nombre": "sucursal"})
    return t.merge(nombres).merge(suc).drop(columns="sd12"), fut
