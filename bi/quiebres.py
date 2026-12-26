"""Detección de quiebres (mediana móvil centrada + MAD) y explicación cruzando tablas."""
import numpy as np
import pandas as pd

VENTANA = 17  # semanas de la mediana móvil
Z_MIN = 4.0   # puntaje robusto mínimo
CAMBIO_MIN = 0.30  # cambio relativo mínimo contra lo esperado


def serie(x, por, valor="cantidad"):
    s = x.pivot_table(index="semana", columns=por, values=valor, aggfunc="sum").fillna(0)
    return s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="W-MON"), fill_value=0)


def detectar(s, ventana=VENTANA, z_min=Z_MIN, cambio_min=CAMBIO_MIN):
    """Devuelve episodios: llave, inicio, fin, esperado y real por semana."""
    out = []
    for llave in s.columns:
        y = s[llave]
        # mediana de las semanas vecinas sin contar la propia (el quiebre no se contamina solo)
        esp = y.rolling(ventana, center=True, min_periods=ventana // 2).median()
        mad = (y - esp).abs().rolling(ventana * 3, center=True, min_periods=ventana).median() * 1.4826
        escala = np.maximum(mad.clip(lower=1.0), np.sqrt(esp.clip(lower=1)))  # conteos: varianza ~ media
        z = (y - esp) / escala
        rel = (y - esp) / esp.clip(lower=1)
        fuerte = (z.abs() >= z_min) & (rel.abs() >= cambio_min)
        # una racha de 3+ semanas seguidas en el mismo sentido cuenta aunque cada semana sea moderada
        debil = (z.abs() >= 1.5) & (rel.abs() >= 0.6)
        racha = debil.groupby(((debil != debil.shift()) | (np.sign(z) != np.sign(z.shift()))).cumsum()).transform("sum") >= 3
        marca = fuerte | (debil & racha)
        grupo = (marca != marca.shift()).cumsum()
        for _, g in y[marca].groupby(grupo[marca]):
            # une episodios separados por una sola semana normal
            out.append(dict(llave=llave, inicio=g.index[0], fin=g.index[-1], semanas=len(g),
                            esperado=float(esp[g.index].sum()), real=float(g.sum()),
                            signo="sube" if g.sum() > esp[g.index].sum() else "baja"))
    e = pd.DataFrame(out)
    if e.empty:
        return e
    e = e.sort_values(["llave", "inicio"]).reset_index(drop=True)
    unir = (e["llave"] == e["llave"].shift()) & (e["inicio"] <= e["fin"].shift() + pd.Timedelta(weeks=2)) & (e["signo"] == e["signo"].shift())
    e["g"] = (~unir).cumsum()
    e = e.groupby("g").agg(llave=("llave", "first"), inicio=("inicio", "min"), fin=("fin", "max"),
                           semanas=("semanas", "sum"), esperado=("esperado", "sum"), real=("real", "sum"),
                           signo=("signo", "first")).reset_index(drop=True)
    e["efecto_unidades"] = e["real"] - e["esperado"]
    return e


def _solapa(ini_a, fin_a, ini_b, fin_b):
    return (pd.to_datetime(ini_a) <= pd.to_datetime(fin_b)) & (pd.to_datetime(fin_a) >= pd.to_datetime(ini_b))


def explicar(ep, nivel, x, d, margen=14):
    """Cruza el episodio con promocion, evento_sucursal, abastecimiento y reporte_epidemiologico."""
    i0, i1 = ep["inicio"], ep["fin"] + pd.Timedelta(days=6)
    p = d["producto"].set_index("producto_id")
    ll = ep["llave"]
    filas = x[(x["semana"] >= ep["inicio"]) & (x["semana"] <= ep["fin"])]
    causa, tablas, detalle = "sin explicación en las tablas de contexto", "venta", ""
    prom = d["promocion"]
    if len(prom):
        pr = prom[_solapa(prom["fecha_inicio"], prom["fecha_fin"], i0 - pd.Timedelta(days=margen), i1)]
        if nivel == "producto":
            pr = pr[pr["producto_id"] == ll]
        elif nivel in ("categoria", "categoria_region"):
            cat = str(ll).split("|")[0]
            pr = pr[(pr["categoria"] == cat) | pr["producto_id"].map(p["categoria"]).eq(cat)]
        else:
            pr = pr.iloc[0:0]
        if len(pr) and ep["signo"] == "sube":
            r = pr.iloc[0]
            causa, tablas = "promoción", "venta + promocion"
            detalle = f"«{r['nombre']}» del {r['fecha_inicio']} al {r['fecha_fin']} con {r['descuento_pct']:.0f} % de descuento"
    ev = d["evento_sucursal"]
    if nivel == "sucursal" and len(ev):
        e = ev[(ev["sucursal_id"] == ll) & _solapa(ev["fecha_inicio"], ev["fecha_fin"].fillna(i1), i0 - pd.Timedelta(days=margen), i1)]
        if len(e):
            r = e.iloc[0]
            causa, tablas = "cambio en la sucursal", "venta + sucursal + evento_sucursal"
            detalle = f"{r['tipo']} del {r['fecha_inicio']} al {r['fecha_fin']}: {r['descripcion']}"
    if nivel == "sucursal" and causa.startswith("sin") and len(ev):
        # una sucursal sube porque otra cerró: ventas que se mueven a la vecina
        e = ev[(ev["sucursal_id"] != ll) & ev["tipo"].isin(["cierre_temporal", "remodelacion"]) &
               _solapa(ev["fecha_inicio"], ev["fecha_fin"].fillna(i1), i0, i1)]
        if len(e) and ep["signo"] == "sube":
            r = e.iloc[0]
            causa, tablas = "ventas trasladadas desde otra sucursal", "venta + sucursal + evento_sucursal"
            detalle = f"la sucursal {r['sucursal_id']} estuvo en {r['tipo']} del {r['fecha_inicio']} al {r['fecha_fin']}"
    ab = d["abastecimiento"]
    if nivel == "producto" and len(ab):
        a = ab[(ab["producto_id"] == ll) & (ab["estado"] != "entregado") &
               _solapa(ab["fecha_pedido"], ab["fecha_pedido"], i0 - pd.Timedelta(days=45), i1)]
        pa = p.loc[ll, "principio_activo"] if ll in p.index else None
        if len(a) and ep["signo"] == "baja":
            causa, tablas = "desabasto del laboratorio", "venta + producto + laboratorio + abastecimiento"
            detalle = f"{len(a)} pedidos no surtidos o parciales (laboratorio {int(a['laboratorio_id'].iloc[0])}) desde {a['fecha_pedido'].min()}"
        elif ep["signo"] == "sube" and pa:
            hermanos = p[(p["principio_activo"] == pa) & (p.index != ll)].index
            a = ab[ab["producto_id"].isin(hermanos) & (ab["estado"] != "entregado") &
                   _solapa(ab["fecha_pedido"], ab["fecha_pedido"], i0 - pd.Timedelta(days=45), i1)]
            if len(a):
                causa, tablas = "sustitución por desabasto de la marca", "venta + producto + abastecimiento"
                detalle = f"el producto {int(a['producto_id'].iloc[0])} con el mismo principio activo no fue surtido"
    ep_ = d["reporte_epidemiologico"]
    if nivel in ("categoria", "region", "categoria_region") and causa.startswith("sin") and len(ep_) and ep["signo"] == "sube":
        ep_ = ep_.assign(semana_inicio=pd.to_datetime(ep_["semana_inicio"]))
        regiones = [str(ll).split("|")[-1]] if nivel != "categoria" else list(ep_["region"].unique())
        mejor = (0, None, 0)
        for rg in regiones:
            ref = ep_[ep_["region"] == rg]
            base = ref["casos_ira"].median()
            ahora = ref[(ref["semana_inicio"] >= ep["inicio"]) & (ref["semana_inicio"] <= ep["fin"])]["casos_ira"].mean()
            if base and ahora / base > mejor[0]:
                mejor = (ahora / base, rg, ahora)
        if mejor[0] >= 2.0:
            causa, tablas = "brote respiratorio", "venta + sucursal(región) + reporte_epidemiologico"
            detalle = f"región {mejor[1]}: {mejor[2]:.0f} casos de IRA por semana, {mejor[0]:.1f} veces lo normal"
    precio = filas["monto"].sum() / max(filas["cantidad"].sum(), 1)
    return dict(causa=causa, tablas=tablas, detalle=detalle, efecto_dinero=round(ep["efecto_unidades"] * precio, 2))


def analizar(d, x, niveles=None):
    """Detecta y explica quiebres en producto, categoría, sucursal y región."""
    x = x.assign(categoria_region=x["categoria"] + "|" + x["region"].fillna(""))
    niveles = niveles or {"producto": "producto_id", "categoria": "categoria", "sucursal": "sucursal_id",
                          "region": "region", "categoria_region": "categoria_region"}
    res = []
    for nivel, col in niveles.items():
        s = serie(x.dropna(subset=[col]), col)
        e = detectar(s)
        for _, ep in e.iterrows():
            res.append({**ep.to_dict(), "nivel": nivel, **explicar(ep, nivel, x, d)})
    r = pd.DataFrame(res)
    if r.empty:
        return r
    r["importancia"] = r["efecto_unidades"].abs()
    return r.sort_values("importancia", ascending=False).reset_index(drop=True)
