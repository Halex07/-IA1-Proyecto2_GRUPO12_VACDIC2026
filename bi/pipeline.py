"""Pipeline parametrizado de la Fase 2 (quiebres, pronóstico, decisiones).
Un solo comando:  python -m bi.pipeline            (lee DB_URL, MODELO, SEMANAS_PRUEBA, FECHA_CORTE, SALIDA)
"""
import base64
import html
import io
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from bi import datos, decisiones, pronostico, quiebres


def config():
    return dict(db_url=os.environ["DB_URL"], modelo=os.environ.get("MODELO", "auto"),
                semanas_prueba=int(os.environ.get("SEMANAS_PRUEBA", 8)),
                fecha_corte=os.environ.get("FECHA_CORTE") or None, salida=os.environ.get("SALIDA", "bi/salida"))


def img(fig):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=90, bbox_inches="tight")
    plt.close(fig)
    return f'<img src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}">'


def tabla(df, **k):
    return df.to_html(index=False, border=0, classes="t", **k)


def grafica_quiebres(x, q, d, n=4):
    figs = []
    nombres = d["producto"].set_index("producto_id")["nombre"].to_dict()
    sucursales = d["sucursal"].set_index("sucursal_id")["nombre"].to_dict()
    col = {"producto": "producto_id", "categoria": "categoria", "sucursal": "sucursal_id", "region": "region"}
    for _, r in q[q["nivel"].isin(col)].head(n).iterrows():
        s = quiebres.serie(x, col[r["nivel"]])[r["llave"]]
        fig, ax = plt.subplots(figsize=(8, 2.6))
        ax.plot(s.index, s.values, lw=1.2)
        ax.plot(s.index, s.rolling(quiebres.VENTANA, center=True, min_periods=5).median(), "--", c="gray", lw=1, label="mediana móvil")
        ax.axvspan(r["inicio"], r["fin"] + pd.Timedelta(days=6), color="tab:red", alpha=0.25, label=r["causa"])
        nombre = nombres.get(r["llave"], sucursales.get(r["llave"], r["llave"])) if r["nivel"] in ("producto", "sucursal") else r["llave"]
        ax.set_title(f"{r['nivel']}: {nombre}  ({r['efecto_unidades']:+.0f} u.)", fontsize=10)
        ax.set_ylabel("unidades/semana"); ax.legend(fontsize=7)
        figs.append(img(fig))
    return figs


def ejecutar(cfg=None):
    cfg = cfg or config()
    d = datos.cargar(cfg["db_url"])
    if cfg["fecha_corte"]:
        corte = pd.Timestamp(cfg["fecha_corte"])
        d["venta"] = d["venta"][pd.to_datetime(d["venta"]["fecha"]) <= corte]
        d["detalle_venta"] = d["detalle_venta"][d["detalle_venta"]["venta_id"].isin(d["venta"]["venta_id"])]
    x = datos.ventas_semanales(d)
    q = quiebres.analizar(d, x)
    p = pronostico.panel(x, d)
    comp, prueba, per = pronostico.evaluar(p, cfg["semanas_prueba"])
    modelo = cfg["modelo"]
    if modelo == "auto":
        modelo = comp[comp["modelo"].isin(pronostico.MODELOS)].sort_values("MAE").iloc[0]["modelo"]
    compras, fut = pronostico.pronosticar(p, d, modelo)
    dec = decisiones.decisiones(q, d)

    # error a nivel producto (suma de sucursales): menos ruido que el de cada sucursal
    g = prueba.groupby(["semana", "producto_id"])[["y", "p_linea_base", f"p_{modelo}"]].sum()
    mae_p = {k: (g["y"] - g[c]).abs().mean() for k, c in [("línea base", "p_linea_base"), (modelo, f"p_{modelo}")]}

    sal = Path(cfg["salida"]); sal.mkdir(parents=True, exist_ok=True)
    q.to_csv(sal / "quiebres.csv", index=False); comp.to_csv(sal / "comparacion_modelos.csv", index=False)
    compras.to_csv(sal / "tabla_compras.csv", index=False)

    fig, ax = plt.subplots(figsize=(6, 2.6)); comp.set_index("modelo")["MAE"].plot.barh(ax=ax); ax.set_xlabel("MAE (unidades/semana)")
    top = compras.groupby("producto_id")["pronostico"].sum().idxmax()
    h = p[(p["producto_id"] == top) & p["y"].notna()].groupby("semana")["y"].sum().tail(26)
    f = fut[fut["producto_id"] == top].groupby("semana")["pronostico"].sum()
    fig2, ax2 = plt.subplots(figsize=(8, 2.6)); ax2.plot(h.index, h.values, label="real"); ax2.plot(f.index, f.values, "r--o", label=f"pronóstico ({modelo})")
    ax2.set_title(d["producto"].set_index("producto_id").loc[top, "nombre"], fontsize=10); ax2.legend(fontsize=8)

    expl = q[~q["causa"].str.startswith("sin")]
    cuerpo = f"""<h2>1. Parámetros</h2><p>Modelo de regresión: <b>{modelo}</b> (parámetro: {cfg['modelo']}) · semanas de prueba: {cfg['semanas_prueba']}
· corte: {cfg['fecha_corte'] or 'ninguno'} · semanas completas: {x['semana'].min():%d/%m/%Y} a {x['semana'].max():%d/%m/%Y}</p>
<h2>2. Quiebres detectados y explicados</h2>
<p>Método: mediana móvil centrada de {quiebres.VENTANA} semanas, puntaje robusto (MAD, con varianza de conteos) y rachas de 3 o más semanas. Se muestran {len(expl)} quiebres explicados con dos o más tablas, de {len(q)} candidatos; el resto no tiene causa en las tablas de contexto y se deja como «sin explicación».</p>
{''.join(grafica_quiebres(x, expl.head(6) if len(expl) else q, d, 6))}
{tabla(expl[['nivel','llave','inicio','fin','signo','efecto_unidades','efecto_dinero','causa','tablas','detalle']], float_format='%.1f')}
<h2>3. Variables derivadas de las explicaciones</h2><p>Rezagos y medias móviles (rezago mínimo = horizonte de 4 semanas, sin mirar el futuro), semana del año, promoción y descuento vigentes, casos respiratorios de la región, desabasto de la marca o del genérico, sucursal abierta o cerrada.</p>
<h2>4. Comparación de modelos (validación temporal)</h2><p>Entrenamiento {per[0]:%d/%m/%Y}–{per[1]:%d/%m/%Y}; prueba {per[2]:%d/%m/%Y}–{per[3]:%d/%m/%Y}.</p>
{tabla(comp.round(3))}{img(fig)}
<p>Error medio por producto (suma de sucursales): línea base {mae_p['línea base']:.2f}, {modelo} {mae_p[modelo]:.2f}. En series de conteos pequeños gran parte del error es ruido que ningún modelo elimina.</p>
<h2>5. Pronóstico de 4 semanas</h2>{img(fig2)}
<h2>6. Tabla de compras (pronóstico + stock de seguridad − existencias)</h2>{tabla(compras[compras['pedir']>0].sort_values('pedir', ascending=False).head(40))}
<p>Productos y sucursales sin pedido: {(compras['pedir']==0).sum()} de {len(compras)}.</p>
<h2>7. Decisiones</h2><ol>{''.join(f'<li>{html.escape(t)}</li>' for t in dec)}</ol>"""
    (sal / "reporte_bi.html").write_text(
        f"<meta charset='utf-8'><title>Reporte de BI</title><style>body{{font-family:sans-serif;max-width:1000px;margin:auto}}"
        f".t{{border-collapse:collapse;font-size:12px}}.t td,.t th{{padding:2px 8px;border-bottom:1px solid #ddd}}img{{max-width:100%}}</style>"
        f"<h1>Reporte de BI — Robotín</h1>{cuerpo}", encoding="utf-8")
    return dict(quiebres=q, comparacion=comp, compras=compras, decisiones=dec, modelo=modelo)


if __name__ == "__main__":
    r = ejecutar()
    print(r["comparacion"].to_string(index=False)); print(f"Reporte en {config()['salida']}/reporte_bi.html")
