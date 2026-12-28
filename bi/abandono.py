"""Clasificador de abandono: un cliente abandona si no compra en los HORIZONTE días siguientes al corte."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

HORIZONTE = 60
PASO = 15  # días entre fechas de corte de entrenamiento
CLASIFICADORES = {
    "logistica": lambda: make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)),
    "arbol": lambda: DecisionTreeClassifier(max_depth=4, min_samples_leaf=15, class_weight="balanced", random_state=0),
    "bosque": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=5, class_weight="balanced", random_state=0, n_jobs=-1),
    "boosting": lambda: GradientBoostingClassifier(random_state=0),
}


def lineas(d):
    v = d["venta"].assign(fecha=lambda t: pd.to_datetime(t["fecha"]))
    x = d["detalle_venta"].merge(v[["venta_id", "fecha", "cliente_id", "sucursal_id"]], on="venta_id")
    x = x.merge(d["producto"][["producto_id", "categoria", "costo"]], on="producto_id")
    x["neto"] = x["precio_unitario"] * (1 - x["descuento"] / 100)
    x["monto"] = x["cantidad"] * x["neto"]
    x["margen"] = x["cantidad"] * (x["neto"] - x["costo"])
    return x[x["cliente_id"].notna()].assign(cliente_id=lambda t: t["cliente_id"].astype(int))


def variables(x, d, corte):
    """Variables con datos ANTERIORES al corte (estrictamente)."""
    corte = pd.Timestamp(corte)
    p = x[x["fecha"] < corte]
    dias = lambda n: p[p["fecha"] >= corte - pd.Timedelta(days=n)]
    por = p.groupby("cliente_id")
    f = pd.DataFrame({
        "recencia": (corte - por["fecha"].max()).dt.days,
        "frecuencia": por["venta_id"].nunique(),
        "monto": por["monto"].sum(),
        "monto_medio": por["monto"].sum() / por["venta_id"].nunique(),
        "antiguedad": (corte - por["fecha"].min()).dt.days,
        "compras_90d": dias(90).groupby("cliente_id")["venta_id"].nunique(),
        "compras_90d_previas": p[(p["fecha"] < corte - pd.Timedelta(days=90)) & (p["fecha"] >= corte - pd.Timedelta(days=180))]
                               .groupby("cliente_id")["venta_id"].nunique(),
        "n_categorias": por["categoria"].nunique(),
        "uso_promos": por["descuento"].apply(lambda s: (s > 0).mean()),
        "sucursal_habitual": por["sucursal_id"].agg(lambda s: s.mode().iloc[0]),
    }).fillna(0)
    f["tendencia"] = f["compras_90d"] - f["compras_90d_previas"]
    f["intervalo_medio"] = f["antiguedad"] / f["frecuencia"].clip(lower=1)
    f["recencia_relativa"] = f["recencia"] / f["intervalo_medio"].clip(lower=1)
    c = d["cliente"].set_index("cliente_id")
    f["afiliado_lealtad"] = pd.Series(f.index.map(c["afiliado_lealtad"]), index=f.index).astype(str).str.lower().isin(["true", "t", "1"]).astype(float)
    return f.drop(columns="compras_90d_previas")


def etiqueta(x, clientes, corte, horizonte=HORIZONTE):
    corte = pd.Timestamp(corte)
    fut = set(x[(x["fecha"] >= corte) & (x["fecha"] < corte + pd.Timedelta(days=horizonte))]["cliente_id"])
    return pd.Series([int(c not in fut) for c in clientes], index=clientes)


def conjunto(x, d, cortes, sucursales):
    partes = []
    for c in cortes:
        f = variables(x, d, c)
        f["y"], f["corte"] = etiqueta(x, f.index, c), pd.Timestamp(c)
        partes.append(f)
    t = pd.concat(partes)
    for s in sucursales:
        t[f"suc_{s}"] = (t["sucursal_habitual"] == s).astype(int)
    return t.drop(columns="sucursal_habitual")


def costos(y, prob, perdida, costo_campana, exito):
    filas = []
    for u in np.arange(0.1, 0.91, 0.05):
        pr = (prob >= u).astype(int)
        tn, fp, fn, tp = confusion_matrix(y, pr, labels=[0, 1]).ravel()
        filas.append(dict(umbral=round(u, 2), precision=precision_score(y, pr, zero_division=0), recall=recall_score(y, pr),
                          contactados=int(tp + fp), costo=round((tp + fp) * costo_campana + fn * perdida + tp * perdida * (1 - exito), 2)))
    return pd.DataFrame(filas)


def entrenar(d, clasificador="auto", umbral="auto", costo_campana=5.0, exito_retencion=0.3, n_cortes=12):
    """Prueba = corte más reciente con etiqueta conocida. Validación = corte anterior cuya etiqueta termina antes
    del corte de prueba. Clasificador y umbral se eligen en validación; la prueba solo se mide."""
    x = lineas(d)
    fin = x["fecha"].max().normalize()
    prueba = fin - pd.Timedelta(days=HORIZONTE)
    entren = [prueba - pd.Timedelta(days=HORIZONTE + PASO * k) for k in range(n_cortes)]
    sucursales = sorted(d["sucursal"]["sucursal_id"])
    tr, te = conjunto(x, d, entren, sucursales), conjunto(x, d, [prueba], sucursales)
    cols = [c for c in tr.columns if c not in ("y", "corte")]
    # validación: último corte de entrenamiento; se entrena solo con cortes cuya etiqueta termina antes de él
    val = tr[tr["corte"] == entren[0]]
    sub = tr[tr["corte"] <= entren[0] - pd.Timedelta(days=HORIZONTE)]
    margen = x.groupby("cliente_id")["margen"].sum() / (x["fecha"].max() - x["fecha"].min()).days * HORIZONTE
    perdida = float(margen.mean())

    def met(y, pred, prob):
        tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
        costo = round((tp + fp) * costo_campana + fn * perdida + tp * perdida * (1 - exito_retencion), 2)
        return dict(costo=costo, precision=precision_score(y, pred, zero_division=0), recall=recall_score(y, pred), f1=f1_score(y, pred),
                    roc_auc=roc_auc_score(y, prob), matriz=confusion_matrix(y, pred, labels=[0, 1]).tolist())
    res = {"linea_base (recencia > 45 días)": met(te["y"], (te["recencia"] > 45).astype(int), te["recencia"])}
    modelos, probs, umbrales, auc_val, tablas = {}, {}, {}, {}, {}
    for n, mk in CLASIFICADORES.items():
        pv = mk().fit(sub[cols], sub["y"]).predict_proba(val[cols])[:, 1]
        auc_val[n], tablas[n] = roc_auc_score(val["y"], pv), costos(val["y"], pv, perdida, costo_campana, exito_retencion)
        t = tablas[n]
        # entre umbrales con costo casi igual (1 %) se prefiere el más alto: menos clientes contactados
        umbrales[n] = float(t.loc[t["costo"] <= t["costo"].min() * 1.01, "umbral"].max())
        modelos[n] = mk().fit(tr[cols], tr["y"])
        probs[n] = modelos[n].predict_proba(te[cols])[:, 1]
    costo_val = {n: float(tablas[n].set_index("umbral").loc[umbrales[n], "costo"]) for n in tablas}
    elegido = clasificador if clasificador != "auto" else min(costo_val, key=lambda n: (costo_val[n], -auc_val[n]))
    u = umbrales[elegido] if umbral == "auto" else float(umbral)
    for n in CLASIFICADORES:
        res[n] = met(te["y"], (probs[n] >= (u if n == elegido else umbrales[n])).astype(int), probs[n])
        res[n]["umbral"], res[n]["roc_auc_validacion"], res[n]["costo_validacion"] = (u if n == elegido else umbrales[n]), auc_val[n], costo_val[n]
    final = dict(res[elegido], umbral=u)

    imp = permutation_importance(modelos[elegido], te[cols], te["y"], scoring="roc_auc", n_repeats=20, random_state=0)
    importancia = pd.Series(imp.importances_mean, index=cols).sort_values(ascending=False)

    todo = pd.concat([tr, te])
    modelo = CLASIFICADORES[elegido]().fit(todo[cols], todo["y"])
    hoy = conjunto(x, d, [fin + pd.Timedelta(days=1)], sucursales)[cols]
    p = pd.DataFrame({"cliente_id": hoy.index, "probabilidad": modelo.predict_proba(hoy)[:, 1]})
    p["en_riesgo"] = p["probabilidad"] >= u
    return dict(modelo=modelo, cols=cols, elegido=elegido, umbral=u, metricas=res, final=final, tabla_umbral=tablas[elegido],
                importancia=importancia, puntajes=p, hoy=hoy, corte_prueba=prueba, cortes_entrenamiento=entren, perdida=perdida,
                prevalencia=float(te["y"].mean()), n_train=len(tr), n_test=len(te), costo_campana=costo_campana,
                corte_validacion=entren[0], modelos=modelos, te=te)


def exportar(r, carpeta):
    """ONNX + metrics.json + puntajes.json (variables y probabilidad de cada cliente al corte)."""
    from skl2onnx import to_onnx
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    X = r["hoy"].astype("float32")
    onx = to_onnx(r["modelo"], X.values[:1], options={id(r["modelo"]): {"zipmap": False}}, target_opset=15)
    (carpeta / "modelo.onnx").write_bytes(onx.SerializeToString())
    (carpeta / "metrics.json").write_text(json.dumps(dict(
        clasificador=r["elegido"], umbral=r["umbral"], variables=r["cols"], horizonte_dias=HORIZONTE,
        fecha_corte_prueba=str(r["corte_prueba"].date()), fechas_entrenamiento=[str(c.date()) for c in r["cortes_entrenamiento"]],
        metricas=r["final"], todas=r["metricas"], prevalencia_prueba=r["prevalencia"], costo_campana=r["costo_campana"],
        perdida_media_por_cliente=r["perdida"],
        importancia={k: round(float(v), 5) for k, v in r["importancia"].head(10).items()},
        medianas={k: float(v) for k, v in r["hoy"].median().items()}, desviaciones={k: float(v) for k, v in r["hoy"].std().fillna(0).items()}, version=pd.Timestamp.now().strftime("%Y%m%d%H%M")), indent=2, default=float), encoding="utf-8")
    pj = r["puntajes"].merge(r["hoy"].reset_index().rename(columns={"index": "cliente_id"}), on="cliente_id")
    (carpeta / "puntajes.json").write_text(pj.to_json(orient="records"), encoding="utf-8")
