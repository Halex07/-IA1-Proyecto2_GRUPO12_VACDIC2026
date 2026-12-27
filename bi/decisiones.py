"""Decisiones de precio y promoción a partir de los quiebres explicados (reglas con datos, sin nombres fijos)."""
import pandas as pd


def decisiones(q, d):
    prod = d["producto"].set_index("producto_id")["nombre"].to_dict()
    nom = lambda k: prod.get(int(k), k) if str(k).lstrip("-").isdigit() else k
    out = []
    for _, r in q[~q["causa"].str.startswith("sin")].iterrows():
        sujeto = nom(r["llave"])
        if r["causa"] == "promoción":
            out.append(f"Promoción en {sujeto} ({r['inicio']:%d/%m/%Y}): vendió {r['efecto_unidades']:+.0f} unidades "
                       f"(Q{r['efecto_dinero']:+,.0f}) sobre lo esperado. Repetirla solo si el margen del producto compensa el descuento, "
                       "y revisar si hubo caída después.")
        elif r["causa"] == "brote respiratorio":
            out.append(f"Brote respiratorio ({r['detalle']}): no descontar {sujeto} en esas semanas, porque la demanda ya sube "
                       f"{r['efecto_unidades']:+.0f} unidades; asegurar existencias antes de que empiece.")
        elif r["causa"] == "desabasto del laboratorio":
            out.append(f"Desabasto en {sujeto}: se perdieron {abs(r['efecto_unidades']):.0f} unidades (Q{abs(r['efecto_dinero']):,.0f}). "
                       "Cambiar o reforzar a otro proveedor y pedir con más anticipación.")
        elif r["causa"].startswith("sustitución"):
            out.append(f"Mientras faltó la marca, {sujeto} vendió {r['efecto_unidades']:+.0f} unidades más: reforzar el genérico "
                       "y comunicarlo en mostrador durante un desabasto.")
        elif r["causa"] in ("cambio en la sucursal", "ventas trasladadas desde otra sucursal"):
            out.append(f"{r['detalle'].capitalize()}: efecto {r['efecto_unidades']:+.0f} unidades. Reasignar inventario y personal "
                       "a la sucursal vecina durante el cierre y avisar a los clientes.")
    return list(dict.fromkeys(out))
