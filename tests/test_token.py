import jwt
import pytest
from robotin.token import firmar, validar


@pytest.fixture(autouse=True)
def secreto(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "s" * 32)


def test_valido():
    assert validar(firmar(1, "cliente", cliente_id=15))["cliente_id"] == 15


@pytest.mark.parametrize("malo", [
    lambda: firmar(1, "gerente")[:-4] + "AAAA",
    lambda: firmar(1, "gerente", minutos=-1),
    lambda: firmar(1, "cliente"),
])
def test_rechazado(malo):
    with pytest.raises(jwt.InvalidTokenError):
        validar(malo())
