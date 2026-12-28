"""Traduce entre las herramientas MCP y Prolog. No decide nada clínico: eso lo hace conocimiento.pl."""
import asyncio

from . import existencias as ex
from . import validacion as v
from .prolog import ErrorProlog, Prolog, at, lst, nuevo_caso

AVISO = "Orientación de apoyo para el farmacéutico: no sustituye la valoración de un profesional de la salud."


class Servicio:
    def __init__(self, prolog: Prolog = None, bd=None):
        self.prolog = prolog or Prolog()
        self.bd = bd or ex.ClienteBaseDatos()

    # ------------------------------------------------------------ utilidades
    def _vocabulario(self):
        return self.prolog.consultar("robotin_vocabulario(V)", "V")

    def _caso(self, edad, peso_kg, embarazo, alergias, meds, sintomas=()):
        edad, peso, emb = v.paciente(edad, peso_kg, embarazo)
        alergias = v.lista_de_textos(alergias, "alergias")
        meds = v.lista_de_textos(meds, "medicamentos_actuales")
        sintomas = v.lista_de_textos(sintomas, "sintomas")
        return edad, peso, emb, alergias, meds, sintomas

    def _con_caso(self, edad, peso, emb, sintomas, alergias, meds, objetivo, salida):
        """Crea el caso, ejecuta `objetivo` (usa la variable Id y la salida `salida`) y lo borra siempre."""
        caso = nuevo_caso()
        crear = (f"robotin_crear_caso({at(caso)},{edad},{peso:.2f},{emb},{lst(sintomas)},"
                 f"{lst(alergias)},{lst(meds)},Entrada)")
        try:
            return caso, self.prolog.consultar(f"{crear},{objetivo.replace('ID', at(caso))},"
                                               f"robotin_borrar_caso({at(caso)})",
                                               f"obj([entrada-Entrada,{salida}])")
        finally:
            self.prolog.borrar_caso(caso)

    # ----------------------------------------------------------------- tools
    async def diagnosticar(self, sintomas, edad, peso_kg, embarazo=False, alergias=None, medicamentos_actuales=None):
        edad, peso, emb, alergias, meds, sintomas = self._caso(edad, peso_kg, embarazo, alergias,
                                                               medicamentos_actuales, sintomas)
        if not sintomas:
            raise v.EntradaInvalida("Indique al menos un síntoma o signo.")
        _, r = await asyncio.to_thread(self._con_caso, edad, peso, emb, sintomas, alergias, meds,
                                       "robotin_diagnosticar(ID,Dx)", "dx-Dx")
        entrada = r["entrada"]
        if not entrada["reconocidos"]:
            voc = self._vocabulario()
            raise v.EntradaInvalida(
                "Ningún síntoma fue reconocido por la base de conocimiento. Use términos como: "
                + ", ".join(voc["sintomas"] + voc["signos"] + voc["signos_alarma"]) + ".")
        dx = r["dx"]
        refiere = dx["referir"]["destino"] != "ninguno"
        if refiere:
            msg = ("SIGNO DE ALARMA: referir al paciente a "
                   + ("EMERGENCIAS de inmediato" if dx["referir"]["destino"] == "emergencias" else "un MÉDICO")
                   + " antes de cualquier recomendación de medicamentos.")
        elif not dx["diagnosticos"]:
            msg = "Ninguna enfermedad de la base coincide con esos síntomas; derivar a un profesional."
        else:
            msg = "Diagnósticos compatibles ordenados por puntaje. Son hipótesis, no un diagnóstico definitivo."
        return {"diagnosticos": dx["diagnosticos"], "referir": dx["referir"], "mensaje": msg,
                "terminos_reconocidos": entrada["reconocidos"], "terminos_no_reconocidos": entrada["no_reconocidos"],
                "aviso": AVISO}

    async def recomendar_medicamento(self, diagnostico, edad, peso_kg, embarazo=False, alergias=None,
                                     medicamentos_actuales=None, sintomas=None):
        edad, peso, emb, alergias, meds, sintomas = self._caso(edad, peso_kg, embarazo, alergias,
                                                               medicamentos_actuales, sintomas)
        dx = v.normalizar(diagnostico)
        if not dx:
            raise v.EntradaInvalida("Indique el diagnóstico (por ejemplo: dengue, influenza, gastritis).")
        try:
            enf = self.prolog.consultar(f"robotin_resolver_enf({at(dx)},E)", "E")
        except ErrorProlog:
            enf = None
        if enf is None:
            raise v.EntradaInvalida(f"Diagnóstico desconocido: '{diagnostico}'. Opciones: "
                                    + ", ".join(self._vocabulario()["enfermedades"]) + ".")
        _, r = await asyncio.to_thread(self._con_caso, edad, peso, emb, sintomas, alergias, meds,
                                       f"robotin_recomendar(ID,{at(enf)},Rec)", "rec-Rec")
        out = r["rec"]
        out["aviso"] = AVISO
        return out

    async def verificar_interacciones(self, medicamentos):
        meds = v.lista_de_textos(medicamentos, "medicamentos", minimo=2, maximo=20)
        r = self.prolog.consultar(f"robotin_interacciones({lst(meds)},R)", "R")
        r["mensaje"] = (f"Se encontraron {len(r['interacciones'])} interacción(es)." if r["interacciones"]
                        else "No hay interacciones registradas en la base de conocimiento "
                             "(cobertura limitada: confirme con el prospecto o un profesional).")
        if r["sin_datos"]:
            r["mensaje"] += " Sin datos en la base para: " + ", ".join(r["sin_datos"]) + "."
        r["aviso"] = AVISO
        return r

    def _medicamento(self, texto):
        m = v.normalizar(texto)
        if not m:
            raise v.EntradaInvalida("Indique el medicamento.")
        try:
            return self.prolog.consultar(f"robotin_resolver_med({at(m)},M)", "M")
        except ErrorProlog:
            voc = self._vocabulario()["medicamentos"]
            raise v.EntradaInvalida(f"Medicamento desconocido: '{texto}'. Medicamentos de la base: "
                                    + ", ".join(voc) + ".") from None

    async def revisar_existencias(self, medicamento, sucursal=None):
        med = self._medicamento(medicamento)
        suc = ex.sucursal(sucursal) if sucursal else None
        sql = ex.sql_existencias([med], suc, solo_con_stock=suc is None)
        if sql is None:
            return {"medicamento": med, "sucursal": suc, "en_catalogo": False, "existencias": [],
                    "mensaje": f"'{med}' no tiene un producto en el catálogo de la farmacia; no se puede revisar existencias."}
        filas = await self.bd.consultar(sql)
        existencias = [{"sucursal": f["sucursal"], "producto": f["producto"], "presentacion": f["presentacion"],
                        "unidades": int(f["existencias"])} for f in filas]
        total = sum(e["unidades"] for e in existencias)
        if suc:
            msg = (f"Hay {total} unidades de {med} en {suc}." if total > 0 else f"No hay existencias de {med} en {suc}.")
        else:
            msg = (f"{med} tiene existencias en: " + ", ".join(sorted({e['sucursal'] for e in existencias})) + "."
                   if existencias else f"No hay existencias de {med} en ninguna sucursal.")
        return {"medicamento": med, "sucursal": suc, "en_catalogo": True, "existencias": existencias,
                "total_unidades": total, "mensaje": msg}

    async def sugerir_alternativa(self, medicamento, sucursal, edad, peso_kg, embarazo=False, alergias=None,
                                  medicamentos_actuales=None, sintomas=None):
        med = self._medicamento(medicamento)
        suc = ex.sucursal(sucursal)
        edad, peso, emb, alergias, meds, sintomas = self._caso(edad, peso_kg, embarazo, alergias,
                                                               medicamentos_actuales, sintomas)
        _, r = await asyncio.to_thread(self._con_caso, edad, peso, emb, sintomas, alergias, meds,
                                       f"robotin_alternativas(ID,{at(med)},Alt)", "alt-Alt")
        alt = r["alt"]
        propuestas, sin_stock, sin_catalogo = [], [], []
        todos = [med] + [a["medicamento"] for a in alt["alternativas_terapeuticas"]]
        sql = ex.sql_existencias(todos, suc)
        filas = await self.bd.consultar(sql) if sql else []

        def stock(m):
            pa = {p for p in ex.PRINCIPIO_BD.get(m, [])}
            return [{"producto": f["producto"], "presentacion": f["presentacion"], "unidades": int(f["existencias"])}
                    for f in filas if str(f["principio_activo"]).strip().lower() in pa and int(f["existencias"]) > 0]

        seguro = alt["seguro_para_paciente"] is True
        equivalentes = stock(med) if seguro else []
        for a in alt["alternativas_terapeuticas"]:
            if a["medicamento"] not in ex.PRINCIPIO_BD:
                sin_catalogo.append(a["medicamento"])
                continue
            s = stock(a["medicamento"])
            if s:
                propuestas.append({**a, "productos_con_existencias": s})
            else:
                sin_stock.append(a["medicamento"])
        refiere = alt["referir"]["destino"] != "ninguno"
        if refiere:
            msg = "Hay signo de alarma: no se proponen alternativas; referir al paciente antes de cualquier tratamiento."
        elif equivalentes or propuestas:
            msg = f"Opciones con existencias en {suc} que no están contraindicadas para este paciente."
        else:
            msg = f"No hay alternativas seguras con existencias en {suc}; probar otra sucursal o referir al paciente."
        return {"medicamento": med, "sucursal": suc, "seguro_para_paciente": seguro, "motivo": alt["motivo"],
                "equivalentes_mismo_principio": equivalentes, "alternativas_terapeuticas": propuestas,
                "sin_existencias": sin_stock, "sin_producto_en_catalogo": sin_catalogo,
                "referir": alt["referir"], "mensaje": msg, "aviso": AVISO}

    # ------------------------------------------------------------- resources
    def enfermedades(self):
        return self.prolog.consultar("robotin_enfermedades(L)", "L")

    def ficha(self, principio_activo):
        m = self._medicamento(principio_activo)
        return self.prolog.consultar(f"robotin_ficha({at(m)},F)", "F")

    def signos_alarma(self):
        return self.prolog.consultar("robotin_signos_alarma(L)", "L")
