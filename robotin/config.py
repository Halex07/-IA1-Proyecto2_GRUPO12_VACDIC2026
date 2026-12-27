"""Lectura de servers.yaml y roles.yaml. Ningún dato de servidores ni de roles está en el código."""
import os
from pathlib import Path

import yaml

AQUI = Path(__file__).parent


def _leer(nombre, variable):
    return yaml.safe_load(Path(os.environ.get(variable, AQUI / nombre)).read_text(encoding="utf-8"))


def servidores():
    return _leer("servers.yaml", "SERVERS_YAML")["servidores"]


def roles():
    return _leer("roles.yaml", "ROLES_YAML")


def tarjetas_del_rol(rol):
    """{tarjeta: [herramientas permitidas]} para ese rol."""
    return roles()["roles"][rol]


def herramientas_a_confirmar():
    return set(roles().get("confirmar", []))
