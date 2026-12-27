"""Interfaz de Robotín (Streamlit):  streamlit run robotin/app.py"""
import asyncio
import json
import os

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from robotin import agente, auth, bitacora, config, mcp_cliente

st.set_page_config(page_title="Robotín", page_icon="💊", layout="wide")
correr = asyncio.run
E = st.session_state


def conectar(sesion):
    """Descubre las tarjetas del rol y arma el agente (se repite con «Actualizar estado»)."""
    cliente, tarjetas = correr(mcp_cliente.descubrir(sesion))
    E.cliente, E.tarjetas, E.robotin = cliente, tarjetas, agente.Robotin(sesion, tarjetas)


def pantalla_login():
    st.title("💊 Robotín")
    st.caption("Asistente inteligente de las farmacias Robotín: precios, existencias, medicamentos, citas y analítica, según tu rol.")
    if not os.environ.get("JWT_SECRET"):
        st.error("Falta la variable de entorno JWT_SECRET.")
        return
    with st.form("login"):
        usuario, clave = st.text_input("Usuario"), st.text_input("Contraseña", type="password")
        if st.form_submit_button("Ingresar"):
            try:
                sesion = auth.autenticar(usuario.strip(), clave)
            except Exception as e:
                bitacora.registrar("error_login", error=str(e)[:200])
                st.error("No se pudo conectar con la base de datos de la farmacia.")
                return
            if not sesion:
                st.error("Usuario o contraseña incorrectos (o demasiados intentos; espera unos minutos).")
                return
            E.sesion, E.chat, E.historial, E.adjuntos, E.recurso = sesion, [], [], [], None
            with st.spinner("Conectando con las tarjetas…"):
                conectar(sesion)
            st.rerun()


def turno(texto, etiqueta=None):
    """Envía un mensaje al agente y guarda la respuesta con sus trazas."""
    adj = "".join(f"[Contexto adjunto de {a['uri']}]\n{a['texto']}\n\n" for a in E.adjuntos)
    E.adjuntos = []
    E.chat.append({"rol": "user", "texto": etiqueta or texto})
    r = correr(E.robotin.responder(E.historial, adj + texto))
    E.historial += [HumanMessage(adj + texto), AIMessage(r.texto)]
    E.chat.append({"rol": "assistant", "texto": r.texto, "trazas": r.trazas})
    E.pendientes = r.pendientes


def confirmar(i):
    p = E.pendientes.pop(i)
    try:
        salida, traza = correr(E.robotin.ejecutar_confirmada(p))
        texto = f"✅ Hecho: **{p['herramienta']}**.\n\n{salida}"
    except Exception as e:
        texto, traza = f"No se pudo ejecutar {p['herramienta']}: {e}", {}
    E.historial.append(AIMessage(texto))
    E.chat.append({"rol": "assistant", "texto": texto, "trazas": [traza] if traza else []})


def cancelar(i):
    p = E.pendientes.pop(i)
    bitacora.registrar("accion_cancelada", usuario=E.sesion.usuario, herramienta=p["herramienta"])
    E.historial.append(AIMessage(f"El usuario canceló {p['herramienta']}."))
    E.chat.append({"rol": "assistant", "texto": "Acción cancelada. No se modificó nada.", "trazas": []})


def mostrar_trazas(trazas):
    if not trazas:
        return
    with st.expander(f"🔎 Trazas ({len(trazas)})"):
        for t in trazas:
            icono = "❌" if t.get("error") else "✅"
            st.markdown(f"{icono} **{t['tarjeta']} · {t['nombre']}** ({t['tipo']}, {t['segundos']} s)")
            st.json({"argumentos": t["argumentos"], "resultado": t["resultado"]}, expanded=False)


def barra_lateral():
    s = E.sesion
    with st.sidebar:
        st.header("💊 Robotín")
        st.caption("Asistente de farmacia que elige solo la herramienta correcta y responde según tu rol.")
        st.markdown(f"**Usuario:** {s.usuario}  \n**Rol:** {s.rol}  \n**Modelo:** {agente.descripcion_modelo()}")
        st.subheader("Tarjetas")
        for t in E.tarjetas.values():
            if t.en_linea:
                st.markdown(f"🟢 **{t.etiqueta}** — en línea ({len(t.herramientas)} herramientas)")
            else:
                st.markdown(f"🔴 **{t.etiqueta}** — caída")
                st.caption(t.error)
        if st.button("Actualizar estado"):
            conectar(s)
            st.rerun()
        if st.button("Cerrar sesión"):
            bitacora.registrar("logout", usuario=s.usuario)
            for k in list(E.keys()):
                del E[k]
            st.rerun()


def pestaña_chat():
    for m in E.chat:
        with st.chat_message(m["rol"]):
            st.markdown(m["texto"])
            mostrar_trazas(m.get("trazas"))
    for i, p in enumerate(E.get("pendientes", [])):
        with st.container(border=True):
            st.warning(f"⚠️ Esta acción **modifica datos** y necesita tu confirmación:\n\n**{p['tarjeta']} · {p['herramienta']}**")
            st.json(p["argumentos"])
            c1, c2 = st.columns(2)
            c1.button("Confirmar", key=f"ok{i}", on_click=confirmar, args=(i,), type="primary")
            c2.button("Cancelar", key=f"no{i}", on_click=cancelar, args=(i,))
    if E.adjuntos:
        st.caption("📎 Se enviará con tu próximo mensaje: " + ", ".join(a["uri"] for a in E.adjuntos))
    if texto := st.chat_input("Escribe tu pregunta…"):
        E.pendientes = []
        with st.spinner("Pensando…"):
            turno(texto)
        st.rerun()


def pestaña_recursos():
    st.caption("Recursos que exponen las tarjetas de tu rol. Puedes abrirlos y adjuntar su contenido a la conversación.")
    items = []
    for t in E.tarjetas.values():
        if t.en_linea:
            items += [(t, r["uri"], r["nombre"], []) for r in t.recursos] + [(t, p["uri"], p["nombre"] + " (plantilla)", p["parametros"]) for p in t.plantillas]
    if not items:
        st.info("No hay recursos disponibles.")
        return
    t, uri, _, params = items[st.selectbox("Recurso", range(len(items)), format_func=lambda i: f"{items[i][0].etiqueta} · {items[i][1]}")]
    for p in params:                                  # las plantillas con parámetros se completan con un formulario
        uri = uri.replace("{" + p + "}", st.text_input(p, key=f"par_{p}"))
    if st.button("Abrir recurso"):
        try:
            texto, traza = correr(mcp_cliente.leer_recurso(E.cliente, t.clave, uri))
            E.recurso = {"uri": uri, "texto": texto}
            E.chat.append({"rol": "assistant", "texto": f"📄 Abrí el recurso `{uri}`.", "trazas": [traza]})
        except BaseException as e:
            st.error(f"No se pudo abrir: {mcp_cliente._mensaje(e)}")
    if E.recurso:
        st.code(E.recurso["texto"][:6000], language="json")
        if st.button("Adjuntar a la conversación"):
            E.adjuntos.append(E.recurso)
            st.success("Adjuntado: se enviará con tu próximo mensaje.")


def pestaña_prompts():
    st.caption("Plantillas que ofrecen las tarjetas de tu rol. Completa sus argumentos y envíalas al agente.")
    items = [(t, p) for t in E.tarjetas.values() if t.en_linea for p in t.prompts]
    if not items:
        st.info("No hay prompts disponibles.")
        return
    t, p = items[st.selectbox("Prompt", range(len(items)), format_func=lambda i: f"{items[i][0].etiqueta} · {items[i][1]['nombre']}")]
    st.write(p["descripcion"])
    args = {a["nombre"]: st.text_input(a["nombre"] + (" *" if a["requerido"] else ""), key=f"arg_{p['nombre']}_{a['nombre']}") for a in p["argumentos"]}
    if st.button("Usar prompt"):
        try:
            mensajes, traza = correr(mcp_cliente.obtener_prompt(E.cliente, t.clave, p["nombre"], {k: v for k, v in args.items() if v}))
        except BaseException as e:
            st.error(f"No se pudo obtener el prompt: {mcp_cliente._mensaje(e)}")
            return
        with st.spinner("Pensando…"):
            turno("\n".join(m.content if isinstance(m.content, str) else str(m.content) for m in mensajes), etiqueta=f"📋 Prompt «{p['nombre']}» ({t.etiqueta})")
        E.chat[-1]["trazas"] = [traza] + E.chat[-1]["trazas"]
        st.success("Enviado: mira la respuesta en la pestaña Chat.")


if "sesion" not in E:
    pantalla_login()
else:
    barra_lateral()
    st.title("💊 Robotín")
    chat, recursos, prompts = st.tabs(["💬 Chat", "📄 Recursos", "📋 Prompts"])
    with chat:
        pestaña_chat()
    with recursos:
        pestaña_recursos()
    with prompts:
        pestaña_prompts()
