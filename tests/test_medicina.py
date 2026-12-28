"""Pruebas de la tarjeta de Medicina: motor Prolog, validaciones, existencias y servidor MCP con token."""
import json
import os
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt
import pytest

os.environ.setdefault("JWT_SECRET", "s" * 40)

from servers.medicina import existencias as ex                      # noqa: E402
from servers.medicina import validacion as val                      # noqa: E402
from servers.medicina.prolog import MotorSubproceso, Prolog, _buscar_swipl   # noqa: E402
from servers.medicina.servicio import Servicio                      # noqa: E402

try:
    SWIPL = _buscar_swipl()
except Exception:                                                    # noqa: BLE001
    SWIPL = None
necesita_prolog = pytest.mark.skipif(not (SWIPL and shutil.which(SWIPL) or SWIPL and os.path.exists(SWIPL)),
                                     reason="SWI-Prolog no está instalado")


class BDFalsa:
    """Simula la tool `consultar` del servidor de Base de datos."""
    def __init__(self, filas=None):
        self.filas, self.sql = filas or [], []

    async def consultar(self, sql):
        self.sql.append(sql)
        return self.filas


def fila(suc, prod, pa, n, pres="tabletas"):
    return {"sucursal": suc, "producto": prod, "presentacion": pres, "principio_activo": pa, "existencias": n}


@pytest.fixture(scope="module")
def prolog():
    return Prolog(MotorSubproceso(SWIPL))


def servicio(prolog, filas=None):
    return Servicio(prolog, BDFalsa(filas))


# ---------------------------------------------------------------- validación
def test_normalizar():
    assert val.normalizar("Dolor de  Cuerpo!") == "dolor_de_cuerpo"
    assert val.normalizar("Acetaminofén") == "acetaminofen"


@pytest.mark.parametrize("edad,peso,emb", [(-1, 60, False), (121, 60, False), (30, 1, False), (30, 301, False),
                                           (30.5, 60, False), (8, 30, True), (30, 60, "si")])
def test_paciente_fuera_de_rango(edad, peso, emb):
    with pytest.raises(val.EntradaInvalida):
        val.paciente(edad, peso, emb)


def test_mensaje_de_rango_claro():
    with pytest.raises(val.EntradaInvalida, match="entre 0 y 120"):
        val.paciente(200, 60, False)


def test_lista_acepta_texto_separado_por_comas():
    assert val.lista_de_textos("fiebre, tos", "x") == ["fiebre", "tos"]


def test_lista_demasiado_larga():
    with pytest.raises(val.EntradaInvalida):
        val.lista_de_textos([str(i) for i in range(31)], "x")


# ---------------------------------------------------------------- existencias
def test_sucursal_normaliza_y_rechaza():
    assert ex.sucursal("zona 10") == "Zona 10"
    assert ex.sucursal("Sucursal Zona10") == "Zona 10"
    assert ex.sucursal("Xela") == "Quetzaltenango"
    with pytest.raises(val.EntradaInvalida, match="Opciones"):
        ex.sucursal("Mixco")


def test_sql_solo_lectura_y_sin_inyeccion():
    sql = ex.sql_existencias(["paracetamol"], "Zona 10")
    assert sql.startswith("SELECT") and "v_inventario" in sql and "'Zona 10'" in sql
    assert ex.sql_existencias(["cetirizina"]) is None
    assert "''" in ex.sql_existencias(["paracetamol"], "O'Brien")        # comilla escapada


class _Falso(BaseHTTPRequestHandler):
    llamadas = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        msg = json.loads(self.rfile.read(n))
        _Falso.llamadas.append((msg.get("method"), self.headers.get("Authorization")))
        if "id" not in msg:
            self.send_response(202); self.end_headers(); return
        if msg["method"] == "initialize":
            res = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "bd", "version": "1"}}
        else:
            res = {"content": [{"type": "text", "text": "{}"}],
                   "structuredContent": {"columnas": ["sucursal", "existencias"], "filas": [["Zona 10", 7]],
                                         "total": 1}}
        cuerpo = ("event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}) + "\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


async def test_cliente_base_datos_habla_mcp_con_token_de_servicio():
    srv = HTTPServer(("127.0.0.1", 0), _Falso)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = ex.ClienteBaseDatos(f"http://127.0.0.1:{srv.server_port}/mcp")
        filas = await c.consultar("SELECT 1")
        assert filas == [{"sucursal": "Zona 10", "existencias": 7}]
        tokens = {a for _, a in _Falso.llamadas}
        d = jwt.decode(next(iter(tokens))[7:], os.environ["JWT_SECRET"], algorithms=["HS256"])
        assert d["rol"] == "farmaceutico"
    finally:
        srv.shutdown()


async def test_cliente_base_datos_caida():
    c = ex.ClienteBaseDatos("http://127.0.0.1:9/mcp", tiempo=2)
    with pytest.raises(ex.ErrorExistencias):
        await c.consultar("SELECT 1")


# ------------------------------------------------------------ motor de Prolog
@necesita_prolog
async def test_diagnostico_ordenado_con_justificacion(prolog):
    r = await servicio(prolog).diagnosticar(["fiebre", "dolor de cuerpo"], 30, 60)
    nombres = [d["enfermedad"] for d in r["diagnosticos"]]
    assert {"dengue", "influenza"} <= set(nombres[:2])
    assert r["diagnosticos"][0]["nivel"] == "medio" and "puntaje" in r["diagnosticos"][0]["justificacion"]
    assert r["referir"]["destino"] == "ninguno"


@necesita_prolog
@pytest.mark.parametrize("signo,destino", [("dificultad para respirar", "emergencias"), ("dolor de pecho", "emergencias"),
                                           ("vómitos persistentes", "medico")])
async def test_signo_de_alarma_refiere_y_no_recomienda(prolog, signo, destino):
    s = servicio(prolog)
    d = await s.diagnosticar(["fiebre", signo], 40, 80)
    assert d["referir"]["destino"] == destino and "ALARMA" in d["mensaje"]
    r = await s.recomendar_medicamento("influenza", 40, 80, sintomas=["fiebre", signo])
    assert r["recomendar"] is False and r["seguros"] == [] and r["referir"]["destino"] == destino


@necesita_prolog
async def test_alergia_a_penicilina_descarta_amoxicilina(prolog):
    r = await servicio(prolog).recomendar_medicamento("faringitis bacteriana", 30, 60, alergias=["penicilina"])
    seguros = {m["medicamento"] for m in r["seguros"]}
    assert "amoxicilina" not in seguros and "azitromicina" in seguros
    d = {x["medicamento"]: x for x in r["descartados"]}
    assert d["amoxicilina"]["tipo"] == "alergia"


@necesita_prolog
async def test_sospecha_de_dengue_excluye_aines(prolog):
    r = await servicio(prolog).recomendar_medicamento("dengue", 30, 60)
    assert [m["medicamento"] for m in r["seguros"]] == ["paracetamol"]
    assert {"ibuprofeno", "aspirina"} <= {d["medicamento"] for d in r["descartados"]}


@necesita_prolog
async def test_ningun_medicamento_contraindicado_en_ningun_caso(prolog):
    """Propiedad de seguridad: nunca aparece como seguro algo que también aparece como descartado."""
    s = servicio(prolog)
    for enf in ["dengue", "influenza", "gastritis", "faringitis", "sinusitis", "bronquitis", "amebiasis"]:
        for alergias in ([], ["penicilina"], ["aines"]):
            for emb, edad in ((False, 30), (True, 28), (False, 12)):
                r = await s.recomendar_medicamento(enf, edad, 55, emb, alergias, ["omeprazol"])
                seguros = {m["medicamento"] for m in r["seguros"]}
                assert not seguros & {d["medicamento"] for d in r["descartados"]}
                if "aines" in alergias:
                    assert not seguros & {"ibuprofeno", "aspirina"}
                if emb:
                    assert not seguros & {"ibuprofeno", "aspirina", "metronidazol"}
                if edad < 18:
                    assert "aspirina" not in seguros


@necesita_prolog
async def test_interaccion_con_medicamento_actual(prolog):
    r = await servicio(prolog).recomendar_medicamento("influenza", 30, 60, medicamentos_actuales=["aspirina"])
    assert "ibuprofeno" not in {m["medicamento"] for m in r["seguros"]}
    assert any(d["tipo"] == "interaccion" for d in r["descartados"]) or any(
        d["medicamento"] == "ibuprofeno" for d in r["descartados"])


@necesita_prolog
async def test_dosis_solo_si_existe_en_el_catalogo(prolog):
    s = servicio(prolog)
    adulto = await s.recomendar_medicamento("dengue", 30, 60)
    assert "500 a 1000 mg" in adulto["seguros"][0]["dosis_referencia"]
    nino = await s.recomendar_medicamento("dengue", 6, 20)
    assert nino["seguros"][0]["dosis_referencia"].startswith("No disponible")
    amoxi = await s.recomendar_medicamento("sinusitis", 30, 60)
    assert all(m["dosis_referencia"].startswith("No disponible") for m in amoxi["seguros"]
               if m["medicamento"] in ("amoxicilina",))


@necesita_prolog
async def test_interacciones_y_sin_datos(prolog):
    r = await servicio(prolog).verificar_interacciones(["Ibuprofeno", "aspirina", "metformina", "diazepam", "dextrometorfano"])
    pares = {tuple(sorted(i["medicamentos"])) for i in r["interacciones"]}
    assert ("aspirina", "ibuprofeno") in pares and ("dextrometorfano", "diazepam") in pares
    assert r["sin_datos"] == ["metformina"] and all(i["gravedad"] and i["explicacion"] for i in r["interacciones"])


@necesita_prolog
async def test_entradas_invalidas_dan_mensajes_claros(prolog):
    s = servicio(prolog)
    with pytest.raises(val.EntradaInvalida, match="Edad fuera de rango"):
        await s.diagnosticar(["fiebre"], 250, 60)
    with pytest.raises(val.EntradaInvalida, match="Ningún síntoma fue reconocido"):
        await s.diagnosticar(["abracadabra"], 30, 60)
    with pytest.raises(val.EntradaInvalida, match="Diagnóstico desconocido"):
        await s.recomendar_medicamento("viruela", 30, 60)
    with pytest.raises(val.EntradaInvalida, match="al menos 2"):
        await s.verificar_interacciones(["aspirina"])
    with pytest.raises(val.EntradaInvalida, match="Medicamento desconocido"):
        await s.revisar_existencias("vibranio")


@necesita_prolog
async def test_inyeccion_en_los_textos_no_rompe_prolog(prolog):
    s = servicio(prolog)
    r = await s.diagnosticar(["fiebre", "x'), halt, ('", "dolor de cuerpo"], 30, 60, alergias=["a'b"])
    assert r["diagnosticos"] and "no_reconocidos" in json.dumps(r)


@necesita_prolog
async def test_los_casos_no_quedan_en_memoria(prolog):
    s = servicio(prolog)
    await s.diagnosticar(["fiebre", "tos"], 30, 60)
    r = prolog.consultar("findall(C, paciente(C,_,_,_,_), L), length(L, N)", "N")
    assert r == 3          # solo los 3 casos de demostración del Proyecto 1


# ------------------------------------------------------------- existencias
@necesita_prolog
async def test_revisar_existencias_en_sucursal(prolog):
    s = servicio(prolog, [fila("Zona 10", "Acetaminofén", "paracetamol", 12)])
    r = await s.revisar_existencias("acetaminofén", "zona 10")
    assert r["medicamento"] == "paracetamol" and r["total_unidades"] == 12 and "12 unidades" in r["mensaje"]
    assert "sucursal = 'Zona 10'" in s.bd.sql[0]


@necesita_prolog
async def test_existencias_sin_producto_en_catalogo(prolog):
    r = await servicio(prolog).revisar_existencias("cetirizina")
    assert r["en_catalogo"] is False


@necesita_prolog
async def test_alternativa_con_existencias(prolog):
    filas = [fila("Zona 10", "Acetaminofén", "paracetamol", 5), fila("Zona 10", "Ibuprofeno", "ibuprofeno", 9)]
    r = await servicio(prolog, filas).sugerir_alternativa("ibuprofeno", "Zona 10", 30, 60, sintomas=["fiebre", "dolor de cuerpo"])
    assert r["seguro_para_paciente"] is False and r["equivalentes_mismo_principio"] == []
    assert [a["medicamento"] for a in r["alternativas_terapeuticas"]] == ["paracetamol"]
    assert r["alternativas_terapeuticas"][0]["productos_con_existencias"][0]["unidades"] == 5


@necesita_prolog
async def test_alternativa_sin_existencias_lo_dice(prolog):
    r = await servicio(prolog, []).sugerir_alternativa("ibuprofeno", "Escuintla", 30, 60, sintomas=["fiebre", "dolor de cuerpo"])
    assert r["alternativas_terapeuticas"] == [] and "No hay alternativas" in r["mensaje"]


@necesita_prolog
async def test_equivalente_mismo_principio_si_es_seguro(prolog):
    filas = [fila("Zona 1", "Ácido acetilsalicílico", "ácido acetilsalicílico", 20)]
    r = await servicio(prolog, filas).sugerir_alternativa("aspirina", "Zona 1", 30, 60)
    assert r["seguro_para_paciente"] is True and r["equivalentes_mismo_principio"][0]["unidades"] == 20


# --------------------------------------------------------------- servidor MCP
def token(rol="farmaceutico", **extra):
    d = {"sub": "u1", "rol": rol, "sucursal_id": 2, "cliente_id": 15 if rol == "cliente" else None,
         "exp": int(time.time()) + 300, **extra}
    return jwt.encode(d, os.environ["JWT_SECRET"], algorithm="HS256")


def cabeceras(tok=None, **extra):
    h = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
         "MCP-Protocol-Version": "2025-06-18", **extra}
    if tok:
        h["Authorization"] = "Bearer " + tok
    return h


@pytest.fixture(scope="module")
def cliente(prolog):
    from starlette.testclient import TestClient
    from servers.medicina.servidor import crear_app
    with TestClient(crear_app(servicio(prolog, [fila("Zona 10", "Acetaminofén", "paracetamol", 4)]))) as c:
        yield c


def rpc(c, metodo, params=None, tok=None):
    r = c.post("/mcp", headers=cabeceras(tok or token()), json={"jsonrpc": "2.0", "id": 1, "method": metodo,
                                                               "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


@necesita_prolog
def test_sin_token_401(cliente):
    assert cliente.post("/mcp", headers=cabeceras(), json={}).status_code == 401


@necesita_prolog
def test_token_con_firma_mala_o_vencido_401(cliente):
    malo = jwt.encode({"sub": "u", "rol": "gerente", "exp": int(time.time()) + 60}, "otro" * 10, algorithm="HS256")
    vencido = jwt.encode({"sub": "u", "rol": "gerente", "exp": int(time.time()) - 5}, os.environ["JWT_SECRET"], algorithm="HS256")
    for t in (malo, vencido, "basura"):
        assert cliente.post("/mcp", headers=cabeceras(t), json={}).status_code == 401


@necesita_prolog
def test_cliente_no_tiene_acceso_403(cliente):
    assert cliente.post("/mcp", headers=cabeceras(token("cliente")), json={}).status_code == 403


@necesita_prolog
def test_origen_no_permitido_403_y_permitido(cliente):
    r = cliente.post("/mcp", headers=cabeceras(token(), Origin="http://malo.example"), json={})
    assert r.status_code == 403
    r = cliente.post("/mcp", headers=cabeceras(token(), Origin="http://localhost:6274"),
                     json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200


@necesita_prolog
@pytest.mark.parametrize("rol", ["farmaceutico", "gerente"])
def test_capacidades_completas(cliente, rol):
    t = token(rol)
    tools = {x["name"] for x in rpc(cliente, "tools/list", tok=t)["result"]["tools"]}
    assert tools == {"diagnosticar", "recomendar_medicamento", "verificar_interacciones",
                     "revisar_existencias", "sugerir_alternativa"}
    uris = {x["uri"] for x in rpc(cliente, "resources/list", tok=t)["result"]["resources"]}
    assert uris == {"medicina://enfermedades", "medicina://signos-alarma"}
    plantillas = rpc(cliente, "resources/templates/list", tok=t)["result"]["resourceTemplates"]
    assert [p["uriTemplate"] for p in plantillas] == ["medicina://medicamentos/{principio_activo}"]
    prompts = {x["name"] for x in rpc(cliente, "prompts/list", tok=t)["result"]["prompts"]}
    assert prompts == {"consulta_paciente", "revisar_tratamiento"}


@necesita_prolog
def test_llamada_valida_e_invalida(cliente):
    ok = rpc(cliente, "tools/call", {"name": "verificar_interacciones",
                                     "arguments": {"medicamentos": ["ibuprofeno", "aspirina"]}})["result"]
    assert not ok.get("isError") and "aspirina" in ok["content"][0]["text"]
    mal = rpc(cliente, "tools/call", {"name": "diagnosticar",
                                      "arguments": {"sintomas": ["fiebre"], "edad": 500, "peso_kg": 60}})["result"]
    assert mal["isError"] is True and "Edad fuera de rango" in mal["content"][0]["text"]


@necesita_prolog
def test_recursos_y_prompts(cliente):
    txt = rpc(cliente, "resources/read", {"uri": "medicina://signos-alarma"})["result"]["contents"][0]["text"]
    assert "emergencias" in txt
    ficha = rpc(cliente, "resources/read", {"uri": "medicina://medicamentos/paracetamol"})["result"]["contents"][0]["text"]
    assert "dosis_referencia" in json.loads(ficha)
    enf = json.loads(rpc(cliente, "resources/read", {"uri": "medicina://enfermedades"})["result"]["contents"][0]["text"])
    assert len(enf) == 12 and "criterios_exclusion" in enf[0]
    p = rpc(cliente, "prompts/get", {"name": "consulta_paciente",
                                     "arguments": {"sintomas": "fiebre", "edad": "30", "sucursal": "Zona 10"}})
    assert "revisar_existencias" in json.dumps(p) and "no sustituye" in json.dumps(p)


@necesita_prolog
def test_encadenamiento_de_la_pregunta_de_ejemplo(cliente):
    """Paciente de 30 años, fiebre y dolor de cuerpo, alérgica a la penicilina, Zona 10."""
    dx = rpc(cliente, "tools/call", {"name": "diagnosticar", "arguments": {
        "sintomas": ["fiebre", "dolor de cuerpo"], "edad": 30, "peso_kg": 60, "alergias": ["penicilina"]}})["result"]
    assert not dx.get("isError")
    rec = rpc(cliente, "tools/call", {"name": "recomendar_medicamento", "arguments": {
        "diagnostico": "dengue", "edad": 30, "peso_kg": 60, "alergias": ["penicilina"]}})["result"]
    assert "paracetamol" in rec["content"][0]["text"]
    ex_ = rpc(cliente, "tools/call", {"name": "revisar_existencias",
                                      "arguments": {"medicamento": "paracetamol", "sucursal": "Zona 10"}})["result"]
    assert "4 unidades" in ex_["content"][0]["text"]
