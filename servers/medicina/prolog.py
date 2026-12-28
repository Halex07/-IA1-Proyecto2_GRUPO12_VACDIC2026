"""Puente con SWI-Prolog. Solo arma el objetivo, lo ejecuta y lee el JSON: no hay lógica clínica aquí.

Dos formas de ejecutar (misma interfaz.pl):
  * janus (la que pide el enunciado): motor embebido en el proceso.
  * swipl como subproceso: un proceso nuevo por consulta, sin estado. Es la alternativa
    cuando janus no se puede instalar (por ejemplo en Windows).
Con PROLOG_BACKEND=auto (por defecto) se usa janus si está disponible.
"""
import json
import os
import shutil
import subprocess
import threading
import uuid
from pathlib import Path

CARPETA = Path(__file__).parent
INTERFAZ = CARPETA / "interfaz.pl"


class ErrorProlog(RuntimeError):
    pass


def at(valor) -> str:
    """Átomo de Prolog entre comillas simples (con escape)."""
    return "'" + str(valor).replace("\\", "\\\\").replace("'", "\\'") + "'"


def lst(valores) -> str:
    return "[" + ",".join(at(v) for v in valores) + "]"


def nuevo_caso() -> str:
    return "c" + uuid.uuid4().hex[:12]


def _buscar_swipl():
    if os.environ.get("SWIPL"):
        return os.environ["SWIPL"]
    ruta = shutil.which("swipl")
    if ruta:
        return ruta
    for cand in (r"C:\Program Files\swipl\bin\swipl.exe", r"C:\Program Files (x86)\swipl\bin\swipl.exe",
                 "/usr/bin/swipl", "/usr/local/bin/swipl", "/opt/swipl/bin/swipl"):
        if Path(cand).exists():
            return cand
    raise ErrorProlog("No se encontró SWI-Prolog (swipl). Instálelo o defina la variable SWIPL.")


class MotorSubproceso:
    nombre = "swipl (subproceso)"

    def __init__(self, swipl=None, tiempo=15):
        self.swipl = swipl or _buscar_swipl()
        self.tiempo = tiempo

    def ejecutar(self, texto: str) -> str:
        p = subprocess.run([self.swipl, "-q", "-g", "robotin_main", "-t", "halt", str(INTERFAZ)],
                           input=texto.encode("utf-8"), capture_output=True, timeout=self.tiempo)
        salida = p.stdout.decode("utf-8", "replace").strip()
        if not salida:
            raise ErrorProlog("Prolog no devolvió resultado: " + p.stderr.decode("utf-8", "replace")[-300:])
        return salida.splitlines()[-1]


class MotorJanus:
    nombre = "janus"

    def __init__(self):
        import janus_swi as janus      # puede lanzar ImportError
        self.janus = janus
        janus.consult(str(INTERFAZ))

    def ejecutar(self, texto: str) -> str:
        r = self.janus.query_once("robotin_janus(Q, J)", {"Q": texto.rstrip().rstrip(".")})
        if not r.get("truth"):
            raise ErrorProlog("Prolog no devolvió resultado")
        return r["J"]


def crear_motor(preferido=None):
    modo = (preferido or os.environ.get("PROLOG_BACKEND", "auto")).lower()
    if modo in ("auto", "janus"):
        try:
            return MotorJanus()
        except Exception as e:                   # noqa: BLE001  (janus no instalado o SWI-Prolog muy viejo)
            if modo == "janus":
                raise ErrorProlog(f"No se pudo iniciar janus: {e}") from e
    return MotorSubproceso()


class Prolog:
    """Ejecuta objetivos con un cerrojo (janus no es seguro entre hilos) y devuelve dicts."""

    def __init__(self, motor=None):
        self.motor = motor or crear_motor()
        self._cerrojo = threading.Lock()

    def consultar(self, objetivo: str, salida: str) -> dict:
        texto = f"({objetivo})-({salida})."
        with self._cerrojo:
            crudo = self.motor.ejecutar(texto)
        datos = json.loads(crudo)
        if isinstance(datos, dict) and "error" in datos and len(datos) == 1:
            raise ErrorProlog(f"Error del motor de Prolog: {datos['error']}")
        return datos

    def borrar_caso(self, caso: str):
        try:
            self.consultar(f"robotin_borrar_caso({at(caso)})", "ok")
        except Exception:                        # noqa: BLE001  (limpieza: nunca debe tapar el error real)
            pass
