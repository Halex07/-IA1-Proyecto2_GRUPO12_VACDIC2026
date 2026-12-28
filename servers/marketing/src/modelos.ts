import { readFile } from "node:fs/promises";
import path from "node:path";
import * as ort from "onnxruntime-node";

export interface MetricasAbandono {
  clasificador: string; umbral: number; variables: string[]; horizonte_dias: number; fecha_corte_prueba: string; version: string;
  metricas: Record<string, number>; importancia: Record<string, number>; medianas: Record<string, number>; desviaciones: Record<string, number>;
}
type Fila = Record<string, number | boolean>;
interface Ficha { id: number | string; nombre: string; requiere_receta: boolean; disponible: boolean }
interface Regla { antecedente: Ficha; consecuente: Ficha; soporte: number; confianza: number; lift: number }
export interface ArchivoReglas { parametros: Record<string, number | string>; nivel: string; reglas: Regla[]; mas_vendidos: Ficha[] }

/** Se cargan una vez al iniciar; ninguna tool reentrena nada. */
export class Modelos {
  private constructor(
    readonly abandono: MetricasAbandono, readonly puntajes: Fila[], private sesion: ort.InferenceSession,
    readonly reglas: ArchivoReglas, readonly metricasReglas: Record<string, unknown>,
  ) {}

  static async cargar(carpeta = process.env.MODELS_DIR ?? "../../models"): Promise<Modelos> {
    const leer = async (...r: string[]) => JSON.parse(await readFile(path.join(carpeta, ...r), "utf-8"));
    const sesion = await ort.InferenceSession.create(path.join(carpeta, "abandono", "modelo.onnx"));
    return new Modelos(await leer("abandono", "metrics.json"), await leer("abandono", "puntajes.json"), sesion, await leer("reglas", "reglas.json"), await leer("reglas", "metrics.json"));
  }

  get versionAbandono() { return { version: this.abandono.version, fecha_corte: this.abandono.fecha_corte_prueba, clasificador: this.abandono.clasificador }; }
  get versionReglas() { return { fecha_corte: (this.metricasReglas as { corte?: string }).corte ?? null, nivel: this.reglas.nivel, parametros: this.reglas.parametros }; }

  /** Ejecuta el ONNX sobre las variables de los clientes dados. */
  async probabilidades(filas: Fila[]): Promise<number[]> {
    const vars = this.abandono.variables;
    const datos = Float32Array.from(filas.flatMap((f) => vars.map((v) => Number(f[v]))));
    const salida = await this.sesion.run({ [this.sesion.inputNames[0]]: new ort.Tensor("float32", datos, [filas.length, vars.length]) });
    const nombre = this.sesion.outputNames.find((n) => n.toLowerCase().includes("prob")) ?? this.sesion.outputNames[1];
    const p = salida[nombre].data as Float32Array;
    return filas.map((_, i) => p[i * 2 + 1]);
  }

  fila(clienteId: number): Fila | undefined { return this.puntajes.find((f) => Number(f.cliente_id) === clienteId); }

  async riesgo(clienteId: number) {
    const f = this.fila(clienteId);
    if (!f) return null;
    const [p] = await this.probabilidades([f]);
    const m = this.abandono;
    const pesos = m.variables
      .map((v) => {
        const desv = (Number(f[v]) - m.medianas[v]) / (m.desviaciones[v] || 1);
        return { variable: v, valor: +Number(f[v]).toFixed(2), mediana_clientes: +m.medianas[v].toFixed(2), influencia: +((m.importancia[v] ?? 0) * Math.abs(desv)).toFixed(4) };
      })
      .sort((a, b) => b.influencia - a.influencia).slice(0, 3);
    return { cliente_id: clienteId, probabilidad_abandono: +p.toFixed(4), umbral: m.umbral, supera_umbral: p >= m.umbral, variables_que_mas_pesan: pesos };
  }

  async ranking(n: number) {
    const p = await this.probabilidades(this.puntajes);
    return this.puntajes
      .map((f, i) => ({ cliente_id: Number(f.cliente_id), probabilidad_abandono: +p[i].toFixed(4) }))
      .filter((r) => r.probabilidad_abandono >= this.abandono.umbral)
      .sort((a, b) => b.probabilidad_abandono - a.probabilidad_abandono)
      .slice(0, n);
  }

  relacionados(producto: string, n: number, rol: string, disponibilidad: Map<number, boolean> | null) {
    const norm = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    const fichas = [...this.reglas.reglas.flatMap((r) => [r.antecedente, r.consecuente]), ...this.reglas.mas_vendidos];
    const objetivo = fichas.find((f) => norm(f.nombre) === norm(producto));
    if (!objetivo) return { encontrado: false, mensaje: `No hay información de «${producto}» en las reglas.`, relacionados: [] };
    const disponible = (f: Ficha) => (disponibilidad?.get(Number(f.id)) ?? f.disponible);
    const permitido = (f: Ficha) => rol !== "cliente" || (!f.requiere_receta && disponible(f)); // regla del negocio para el cliente
    const reglas = this.reglas.reglas
      .filter((r) => r.antecedente.id === objetivo.id && permitido(r.consecuente))
      .sort((a, b) => b.lift - a.lift || b.confianza - a.confianza).slice(0, n)
      .map((r) => ({ producto: r.consecuente.nombre, soporte: r.soporte, confianza: r.confianza, lift: r.lift, origen: "regla de asociación" }));
    const usados = new Set([objetivo.nombre, ...reglas.map((r) => r.producto)]);
    const complemento = this.reglas.mas_vendidos
      .filter((f) => !usados.has(f.nombre) && permitido(f)).slice(0, Math.max(0, n - reglas.length))
      .map((f) => ({ producto: f.nombre, origen: "complemento: más vendidos (sin regla)" }));
    return { encontrado: true, producto: objetivo.nombre, relacionados: [...reglas, ...complemento], modelo: this.versionReglas };
  }
}
