"""Reglas de asociación (Apriori / FP-Growth): qué productos se compran juntos."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder


def canastas(d, nivel="producto_id"):
    """Una canasta por venta. nivel: producto_id, principio_activo o categoria."""
    v = d["venta"].assign(fecha=lambda t: pd.to_datetime(t["fecha"]))[["venta_id", "fecha"]]
    x = d["detalle_venta"].merge(v, on="venta_id").merge(d["producto"][["producto_id", "principio_activo", "categoria"]], on="producto_id")
    return x.groupby("venta_id").agg(fecha=("fecha", "first"), items=(nivel, lambda s: sorted(set(s))))


def minar(cestas, soporte_min=0.003, confianza_min=0.2, algoritmo="fpgrowth"):
    te = TransactionEncoder()
    m = pd.DataFrame(te.fit(cestas).transform(cestas), columns=te.columns_)
    freq = (fpgrowth if algoritmo == "fpgrowth" else apriori)(m, min_support=soporte_min, use_colnames=True)
    if freq.empty:
        return pd.DataFrame(columns=["antecedente", "consecuente", "soporte", "confianza", "lift"])
    r = association_rules(freq, metric="confidence", min_threshold=confianza_min)
    r = r[(r["lift"] > 1) & (r["antecedents"].map(len) == 1) & (r["consequents"].map(len) == 1)]   # lift <= 1 se descarta
    r = pd.DataFrame({"antecedente": r["antecedents"].map(lambda s: next(iter(s))), "consecuente": r["consequents"].map(lambda s: next(iter(s))),
                      "soporte": r["support"], "confianza": r["confidence"], "lift": r["lift"]})
    return r.sort_values("lift", ascending=False).reset_index(drop=True)


def recomendar(reglas, item, vetados=(), n=5):
    r = reglas[(reglas["antecedente"] == item) & ~reglas["consecuente"].isin(vetados)]
    return list(r.sort_values(["lift", "confianza"], ascending=False)["consecuente"].head(n))


def evaluar(cestas, semanas_prueba=8, n=5, vetados=(), **kw):
    """Mina con lo antiguo y mide el acierto@n en las canastas de las últimas semanas."""
    corte = cestas["fecha"].max() - pd.Timedelta(weeks=semanas_prueba)
    antiguo, nuevo = cestas[cestas["fecha"] < corte], cestas[cestas["fecha"] >= corte]
    reglas = minar(antiguo["items"].tolist(), **kw)
    top = antiguo["items"].explode().value_counts()
    aciertos = aciertos_base = aciertos_hib = total = 0
    for items in nuevo["items"]:
        if len(items) < 2:
            continue
        for a in items:
            total += 1
            otros = set(items) - {a}
            rec = recomendar(reglas, a, vetados, n)
            relleno = [i for i in top.index if i != a and i not in vetados and i not in rec]
            aciertos += bool(otros & set(rec))
            aciertos_hib += bool(otros & set((rec + relleno)[:n]))   # reglas primero, completa con los más vendidos
            aciertos_base += bool(otros & set([i for i in top.index if i != a and i not in vetados][:n]))
    return reglas, dict(acierto_reglas=aciertos / max(total, 1), acierto_hibrido=aciertos_hib / max(total, 1), acierto_mas_vendidos=aciertos_base / max(total, 1),
                        casos=total, corte=str(corte.date()), canastas_entrenamiento=len(antiguo), canastas_prueba=len(nuevo),
                        reglas=len(reglas))


def vetados_cliente(d):
    """Regla del negocio para el rol cliente: nada con receta ni sin existencias."""
    p = d["producto"].set_index("producto_id")
    inv = d["inventario"].sort_values("fecha").groupby(["producto_id", "sucursal_id"]).tail(1).groupby("producto_id")["existencias"].sum()
    return set(p.index[p["requiere_receta"].astype(str).str.lower().isin(["true", "t", "1"])]) | set(i for i in p.index if inv.get(i, 0) <= 0)


def exportar(reglas, d, params, metricas, carpeta, nivel="producto_id", mas_vendidos=()):
    """JSON con las reglas, marcando qué productos requieren receta y cuáles tienen existencias."""
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    prod = d["producto"].set_index("producto_id")
    inv = d["inventario"].sort_values("fecha").groupby("producto_id").tail(4).groupby("producto_id")["existencias"].sum()
    nombre = lambda i: prod.loc[i, "nombre"] if nivel == "producto_id" else str(i)
    def ficha(i):
        if nivel != "producto_id":
            return dict(id=i, nombre=str(i), requiere_receta=False, disponible=True)
        return dict(id=int(i), nombre=nombre(i), requiere_receta=str(prod.loc[i, "requiere_receta"]).lower() in ("true", "t", "1"), disponible=bool(inv.get(i, 0) > 0))
    salida = [dict(antecedente=ficha(r.antecedente), consecuente=ficha(r.consecuente), soporte=round(r.soporte, 5),
                   confianza=round(r.confianza, 4), lift=round(r.lift, 3)) for r in reglas.itertuples()]
    (carpeta / "reglas.json").write_text(json.dumps(dict(parametros=params, nivel=nivel, reglas=salida,
                                                       mas_vendidos=[ficha(i) for i in mas_vendidos]), ensure_ascii=False, indent=1), encoding="utf-8")
    (carpeta / "metrics.json").write_text(json.dumps(dict(**metricas, **params), indent=2, default=float), encoding="utf-8")


def combos(reglas, d, n=3):
    """Combos propuestos: mayor lift y margen combinado (reglas de producto)."""
    p = d["producto"].set_index("producto_id")
    p["requiere_receta"] = p["requiere_receta"].astype(str).str.lower().isin(["true", "t", "1"])
    marg = (p["precio_venta"] - p["costo"]).to_dict()
    r = reglas.assign(margen=lambda t: t["antecedente"].map(marg) + t["consecuente"].map(marg)).copy()
    r["puntaje"] = r["lift"] * r["margen"]
    r["receta"] = r["antecedente"].map(p["requiere_receta"]) | r["consecuente"].map(p["requiere_receta"])
    return r[~r["receta"]].sort_values("puntaje", ascending=False).drop_duplicates(subset=["margen"]).head(n)
