"""Existencias: se piden por MCP al servidor de Base de datos (tool `consultar` sobre v_inventario)
con un token de servicio de rol farmacéutico. Cliente mínimo de Streamable HTTP (JSON-RPC), sin dependencias."""
import asyncio
import json
import os
import time
import urllib.error
import urllib.request

import jwt

from .validacion import EntradaInvalida, normalizar

SUCURSALES = {"zona_1": "Zona 1", "zona_10": "Zona 10", "quetzaltenango": "Quetzaltenango",
              "escuintla": "Escuintla"}
ALIAS_SUCURSAL = {"xela": "quetzaltenango", "quetzal": "quetzaltenango", "z1": "zona_1", "z10": "zona_10",
                  "zona1": "zona_1", "zona10": "zona_10", "guatemala_zona_1": "zona_1"}

# Principio activo de la base de la farmacia para cada medicamento del motor (datos, no lógica clínica).
PRINCIPIO_BD = {
    "paracetamol": ["paracetamol"], "ibuprofeno": ["ibuprofeno"],
    "aspirina": ["ácido acetilsalicílico"], "loratadina": ["loratadina"], "omeprazol": ["omeprazol"],
    "amoxicilina": ["amoxicilina"], "dextrometorfano": ["dextrometorfano"],
    "sales_rehidratacion": ["sales de rehidratación"],
}


class ErrorExistencias(RuntimeError):
    pass


def sucursal(texto):
    """Normaliza el nombre de sucursal o lanza EntradaInvalida con las opciones válidas."""
    n = normalizar(texto)
    for pref in ("sucursal_", "farmacia_"):
        if n.startswith(pref):
            n = n[len(pref):]
    n = ALIAS_SUCURSAL.get(n, n)
    if n not in SUCURSALES:
        raise EntradaInvalida(f"Sucursal desconocida: '{texto}'. Opciones: {', '.join(SUCURSALES.values())}.")
    return SUCURSALES[n]


def _lit(s):
    return "'" + str(s).replace("'", "''") + "'"


def sql_existencias(medicamentos, suc=None, solo_con_stock=False):
    """SELECT de solo lectura sobre v_inventario. Los valores salen de listas fijas, no del usuario."""
    principios = sorted({p for m in medicamentos for p in PRINCIPIO_BD.get(m, [])})
    if not principios:
        return None
    where = ["lower(btrim(principio_activo)) IN (" + ", ".join(_lit(p) for p in principios) + ")"]
    if suc:
        where.append(f"sucursal = {_lit(suc)}")
    if solo_con_stock:
        where.append("existencias > 0")
    return ("SELECT sucursal, producto, presentacion, principio_activo, existencias FROM v_inventario WHERE "
            + " AND ".join(where) + " ORDER BY sucursal, producto")


def token_servicio(minutos=2):
    return jwt.encode({"sub": "servicio-medicina", "rol": "farmaceutico", "cliente_id": None, "sucursal_id": 1,
                       "exp": int(time.time()) + minutos * 60}, os.environ["JWT_SECRET"], algorithm="HS256")


def _leer(cuerpo: bytes, tipo: str):
    texto = cuerpo.decode("utf-8", "replace")
    if "text/event-stream" in tipo:
        for linea in texto.splitlines():
            if linea.startswith("data:") and linea[5:].strip():
                d = json.loads(linea[5:])
                if "result" in d or "error" in d:
                    return d
        raise ErrorExistencias("Respuesta vacía del servidor de Base de datos")
    return json.loads(texto) if texto.strip() else {}


class ClienteBaseDatos:
    """Llama la tool `consultar` del servidor de Base de datos por MCP (Streamable HTTP)."""

    def __init__(self, url=None, tiempo=10):
        self.url = url or os.environ.get("BASEDATOS_URL", "http://localhost:8004/mcp")
        self.tiempo = tiempo

    def _post(self, cuerpo, sesion=None):
        cab = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "Authorization": f"Bearer {token_servicio()}", "MCP-Protocol-Version": "2025-06-18"}
        if sesion:
            cab["Mcp-Session-Id"] = sesion
        req = urllib.request.Request(self.url, data=json.dumps(cuerpo).encode(), headers=cab, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.tiempo) as r:
                return r.headers.get("Mcp-Session-Id"), _leer(r.read(), r.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as e:
            raise ErrorExistencias(f"El servidor de Base de datos respondió {e.code}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ErrorExistencias(f"No se pudo consultar la Base de datos ({self.url}): {e}") from e

    def _consultar(self, sql):
        sesion, r = self._post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "robotin-medicina", "version": "1.0"}}})
        if "error" in r:
            raise ErrorExistencias(f"Base de datos rechazó la conexión: {r['error'].get('message')}")
        try:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sesion)
        except ErrorExistencias:
            pass                                  # servidores sin estado no lo necesitan
        _, r = self._post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                           "params": {"name": "consultar", "arguments": {"sql": sql}}}, sesion)
        if "error" in r:
            raise ErrorExistencias(f"Base de datos: {r['error'].get('message')}")
        res = r.get("result", {})
        datos = res.get("structuredContent")
        if datos is None:
            texto = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
            if res.get("isError"):
                raise ErrorExistencias(f"Base de datos: {texto[:200]}")
            datos = json.loads(texto)
        return datos

    async def consultar(self, sql):
        """Devuelve una lista de dicts (columna -> valor)."""
        datos = await asyncio.to_thread(self._consultar, sql)
        cols = datos["columnas"]
        return [dict(zip(cols, fila)) for fila in datos["filas"]]
