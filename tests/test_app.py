"""La interfaz se ejecuta de verdad con streamlit.testing, con servidores MCP reales y un modelo simulado."""
from pathlib import Path

from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from robotin import agente, auth
from tests.test_robotin import CLIENTE, ModeloGuion, config_yaml, llamada, servidores  # noqa: F401


def abrir(monkeypatch, guion):
    monkeypatch.setattr(auth, "autenticar", lambda u, c: CLIENTE if (u, c) == ("cliente15", "ok") else None)
    monkeypatch.setattr(agente, "crear_modelo", lambda: ModeloGuion(guion=guion))
    at = AppTest.from_file(str(Path(__file__).parent.parent / "robotin" / "app.py"), default_timeout=30).run()
    at.text_input[0].set_value("cliente15"); at.text_input[1].set_value("ok")
    return at


def test_login_incorrecto(config_yaml, monkeypatch):
    at = abrir(monkeypatch, [])
    at.text_input[1].set_value("mala")
    at.button[0].click().run()
    assert any("incorrectos" in e.value for e in at.error)


def test_sesion_estado_de_tarjetas_chat_y_confirmacion(config_yaml, monkeypatch):
    at = abrir(monkeypatch, [llamada("consultar_precio", {"producto": "ibuprofeno"}), AIMessage("Cuesta Q15.00."),
                             llamada("agendar_cita", {"servicio": "Vacunación", "sucursal": "Zona 1", "inicio": "2027-01-04T09:00"}), AIMessage("Confirma con el botón.")])
    at.button[0].click().run()
    assert not at.exception, at.exception
    lateral = " ".join(m.value for m in at.sidebar.markdown)
    assert "cliente15" in lateral and "🟢" in lateral and "cliente" in lateral
    at.chat_input[0].set_value("¿cuánto cuesta el ibuprofeno?").run()
    assert any("Q15.00" in m.value for m in at.chat_message[-1].markdown)
    assert any("Trazas" in e.label for e in at.chat_message[-1].expander)
    at.chat_input[0].set_value("agéndame una vacuna").run()
    assert any("confirmación" in w.value for w in at.warning)          # aparece el aviso con los botones
    assert [b.label for b in at.button if b.label in ("Confirmar", "Cancelar")] == ["Confirmar", "Cancelar"]
