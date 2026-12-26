"""Fase 2, módulos 11 y 12: entrena abandono y reglas y deja los artefactos en models/.
Un comando:  python -m bi.modelos   (DB_URL, CLASIFICADOR, UMBRAL, NIVEL_CANASTA, SOPORTE_MIN, CONFIANZA_MIN, ALGORITMO, MODELS_DIR)
"""
import html
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from bi import abandono, datos, reglas
from bi.pipeline import img, tabla


def ejecutar():
    e = os.environ.get
    d = datos.cargar(e("DB_URL"))
    carpeta = Path(e("MODELS_DIR", "models"))
    # ---- abandono ----
    r = abandono.entrenar(d, e("CLASIFICADOR", "auto"), e("UMBRAL", "auto") if e("UMBRAL", "auto") == "auto" else float(e("UMBRAL")),
                          float(e("COSTO_CAMPANA", 5)), float(e("EXITO_RETENCION", 0.3)))
    abandono.exportar(r, carpeta / "abandono")
    # ---- reglas ----
    nivel = e("NIVEL_CANASTA", "producto_id")
    params = dict(soporte_min=float(e("SOPORTE_MIN", 0.003)), confianza_min=float(e("CONFIANZA_MIN", 0.2)), algoritmo=e("ALGORITMO", "fpgrowth"))
    c = reglas.canastas(d, nivel)
    vet = reglas.vetados_cliente(d) if nivel == "producto_id" else set()
    _, m_todos = reglas.evaluar(c, 8, 5, **params)
    _, m_cliente = reglas.evaluar(c, 8, 5, vetados=vet, **params)
    rg = reglas.minar(c["items"].tolist(), **params)
    mas = c["items"].explode().value_counts().head(10).index
    reglas.exportar(rg, d, params, dict(todos=m_todos, rol_cliente=m_cliente), carpeta / "reglas", nivel, mas)
    nombre = d["producto"].set_index("producto_id")["nombre"]
    ver = rg.assign(antecedente=rg["antecedente"].map(nombre).fillna(rg["antecedente"]), consecuente=rg["consecuente"].map(nombre).fillna(rg["consecuente"])).round(3)
    cb = reglas.combos(rg, d) if nivel == "producto_id" and len(rg) else pd.DataFrame()

    # ---- reporte ----
    fig, ax = plt.subplots(figsize=(6, 3)); r["importancia"].head(8).iloc[::-1].plot.barh(ax=ax); ax.set_xlabel("caída del ROC-AUC al permutar")
    imp = img(fig)
    mt = pd.DataFrame(r["metricas"]).T.drop(columns="matriz").round(3)
    mt.insert(0, "modelo", mt.index)
    f = r["final"]; (tn, fp), (fn, tp) = f["matriz"]
    top = r["puntajes"].sort_values("probabilidad", ascending=False).head(15).round(3)
    cuerpo = f"""<h2>Abandono de clientes</h2>
<p>Etiqueta: no compra en los {abandono.HORIZONTE} días siguientes al corte. Variables calculadas solo con datos anteriores al corte.
Prueba: corte {r['corte_prueba']:%d/%m/%Y} ({r['n_test']} clientes, {r['prevalencia']:.0%} abandonan). Validación: corte {r['corte_validacion']:%d/%m/%Y}. Entrenamiento: {r['n_train']} filas de {len(r['cortes_entrenamiento'])} cortes anteriores.
Clasificador elegido: <b>{r['elegido']}</b>, umbral <b>{r['umbral']}</b>, elegidos en validación por costo (campaña Q{r['costo_campana']:.0f} por cliente; pérdida media Q{r['perdida']:.0f} por cliente que se va).</p>
{tabla(mt)}
<p>Matriz de confusión del elegido en prueba: verdaderos negativos {tn}, falsos positivos {fp}, falsos negativos {fn}, verdaderos positivos {tp}.</p>
<h3>Umbral contra precision, recall y costo (validación)</h3>{tabla(r['tabla_umbral'].round(3))}
<h3>Variables que más pesan (importancia por permutación)</h3>{imp}
<h3>Clientes con mayor riesgo hoy</h3>{tabla(top)}
<h2>Reglas de asociación</h2><p>Nivel de canasta: {nivel}; {params['algoritmo']} con soporte mínimo {params['soporte_min']} y confianza mínima {params['confianza_min']}; se descartan reglas con lift ≤ 1. Acierto@5 en las canastas desde {m_todos['corte']}:
reglas solas <b>{m_todos['acierto_reglas']:.1%}</b>, reglas + más vendidos <b>{m_todos['acierto_hibrido']:.1%}</b>, solo más vendidos <b>{m_todos['acierto_mas_vendidos']:.1%}</b> ({m_todos['casos']} casos).
Rol cliente (sin recetas ni agotados): {m_cliente['acierto_hibrido']:.1%} contra {m_cliente['acierto_mas_vendidos']:.1%}.</p>
{tabla(ver)}
<h3>Combos propuestos</h3>{tabla(cb.assign(antecedente=cb['antecedente'].map(nombre), consecuente=cb['consecuente'].map(nombre))[['antecedente','consecuente','lift','confianza','margen']].round(2)) if len(cb) else '<p>Sin reglas.</p>'}"""
    Path(e("SALIDA", "bi/salida")).mkdir(parents=True, exist_ok=True)
    Path(e("SALIDA", "bi/salida"), "reporte_modelos.html").write_text(
        f"<meta charset='utf-8'><style>body{{font-family:sans-serif;max-width:1000px;margin:auto}}.t{{border-collapse:collapse;font-size:12px}}.t td,.t th{{padding:2px 8px;border-bottom:1px solid #ddd}}img{{max-width:100%}}</style><h1>Reporte de modelos de ML</h1>{cuerpo}", encoding="utf-8")
    return r, m_todos, m_cliente


if __name__ == "__main__":
    r, mt, mc = ejecutar()
    print(r["elegido"], r["umbral"], {k: round(v, 3) for k, v in r["final"].items() if isinstance(v, float)}); print(mt)
