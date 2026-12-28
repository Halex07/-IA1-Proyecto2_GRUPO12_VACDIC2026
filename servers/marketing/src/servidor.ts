import { McpServer, ResourceTemplate } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";
import type { Rol } from "./auth.js";
import type { FuenteDatos } from "./datos.js";
import type { Modelos } from "./modelos.js";
import { campana, DEFINICIONES, evaluarK, promedios, segmentar, VARIABLES, type Segmentacion, type Variable } from "./segmentos.js";

/** Estado compartido entre solicitudes (la última segmentación). */
export interface Contexto { fuente: FuenteDatos; modelos: Modelos; estado: { ultima?: Segmentacion; contador: number } }

const texto = (o: unknown) => ({ content: [{ type: "text" as const, text: typeof o === "string" ? o : JSON.stringify(o, null, 2) }] });
const error = (m: string) => ({ isError: true, content: [{ type: "text" as const, text: m }] });
const seguro = <A>(f: (a: A) => Promise<ReturnType<typeof texto>>) => async (a: A) => {
  try { return await f(a); } catch (e) { return error(e instanceof Error ? e.message : String(e)); }
};
const sinSegmentar = "Todavía no hay segmentación: ejecute segmentar_clientes primero.";

/** Cada rol recibe solo sus capacidades: cliente y farmacéutico, únicamente productos_relacionados. */
export function construir(rol: Rol, ctx: Contexto): McpServer {
  const s = new McpServer({ name: "marketing", version: "1.0.0" });
  const gerente = rol === "gerente";

  s.registerTool("productos_relacionados", {
    description: "Productos que se compran junto con el indicado, según reglas de asociación (soporte, confianza y lift). Para el cliente excluye productos con receta y sin existencias.",
    inputSchema: { producto: z.string().min(1), n: z.number().int().min(1).max(20).default(5) },
  }, seguro(async ({ producto, n }) => texto(ctx.modelos.relacionados(producto, n, rol, await ctx.fuente.disponibilidad()))));

  if (!gerente) return s;

  s.registerTool("evaluar_k", {
    description: "Calcula inercia (método del codo) y coeficiente de silueta para cada k y sugiere un k con su justificación.",
    inputSchema: { k_min: z.number().int().min(2).default(2), k_max: z.number().int().max(30).default(10) },
  }, seguro(async ({ k_min, k_max }) => texto(evaluarK(await ctx.fuente.clientes(), k_min, k_max))));

  s.registerTool("segmentar_clientes", {
    description: "Ejecuta K-means con variables escaladas. El k lo decide el usuario (o evaluar_k). Devuelve tamaños, centroides en escala original y silueta.",
    inputSchema: { k: z.number().int().min(2).max(30), variables: z.array(z.enum(VARIABLES)).optional() },
  }, seguro(async ({ k, variables }) => {
    const seg = segmentar(await ctx.fuente.clientes(), k, (variables as Variable[] | undefined) ?? [...VARIABLES], ++ctx.estado.contador);
    ctx.estado.ultima = seg;
    return texto({ segmentacion_id: seg.id, k: seg.k, silueta: seg.silueta, variables: seg.variables,
      segmentos: seg.segmentos.map((x) => ({ id: x.id, nombre: x.nombre, tamano: x.tamano, centroide: x.centroide })) });
  }));

  s.registerTool("describir_segmento", {
    description: "Perfil del segmento: recencia, frecuencia y monto promedio, categorías y sucursales principales, uso de promociones y nombre.",
    inputSchema: { segmento_id: z.number().int().min(0) },
  }, seguro(async ({ segmento_id }) => {
    const seg = ctx.estado.ultima;
    if (!seg) return error(sinSegmentar);
    const x = seg.segmentos[segmento_id];
    return x ? texto({ segmentacion_id: seg.id, ...x }) : error(`No existe el segmento ${segmento_id}; hay del 0 al ${seg.k - 1}.`);
  }));

  s.registerTool("segmento_de_cliente", {
    description: "Segmento al que pertenece un cliente y su distancia al centroide.",
    inputSchema: { cliente_id: z.number().int() },
  }, seguro(async ({ cliente_id }) => {
    const seg = ctx.estado.ultima;
    if (!seg) return error(sinSegmentar);
    const a = seg.asignacion.get(cliente_id);
    return a ? texto({ cliente_id, segmento: a.segmento, nombre: seg.segmentos[a.segmento].nombre, distancia_al_centroide: a.distancia }) : error(`El cliente ${cliente_id} no está en la segmentación.`);
  }));

  s.registerTool("riesgo_abandono", {
    description: "Probabilidad de abandono del cliente según el modelo ONNX de la Fase 2, si supera el umbral y las variables que más pesan en su caso.",
    inputSchema: { cliente_id: z.number().int() },
  }, seguro(async ({ cliente_id }) => {
    const r = await ctx.modelos.riesgo(cliente_id);
    return r ? texto({ ...r, modelo: ctx.modelos.versionAbandono }) : error(`No hay datos del cliente ${cliente_id} en el modelo de abandono.`);
  }));

  s.registerTool("clientes_en_riesgo", {
    description: "Los n clientes con mayor probabilidad de abandono por encima del umbral, con su segmento si ya hay segmentación.",
    inputSchema: { n: z.number().int().min(1).max(200).default(20), segmento_id: z.number().int().min(0).optional() },
  }, seguro(async ({ n, segmento_id }) => {
    const seg = ctx.estado.ultima;
    if (segmento_id !== undefined && !seg) return error(sinSegmentar);
    const todos = await ctx.modelos.ranking(10_000);
    const lista = todos
      .map((r) => ({ ...r, segmento: seg?.asignacion.get(r.cliente_id)?.segmento ?? null }))
      .filter((r) => segmento_id === undefined || r.segmento === segmento_id).slice(0, n)
      .map((r) => ({ ...r, nombre_segmento: r.segmento === null ? null : seg!.segmentos[r.segmento].nombre }));
    return texto({ umbral: ctx.modelos.abandono.umbral, total_sobre_umbral: todos.length, clientes: lista, modelo: ctx.modelos.versionAbandono });
  }));

  s.registerTool("proponer_campana", {
    description: "Campaña concreta para un segmento: objetivo, productos, canal, descuento, mensaje y métrica de éxito, justificada con su perfil.",
    inputSchema: { segmento_id: z.number().int().min(0), objetivo: z.string().optional() },
  }, seguro(async ({ segmento_id, objetivo }) => {
    const seg = ctx.estado.ultima;
    if (!seg) return error(sinSegmentar);
    const x = seg.segmentos[segmento_id];
    return x ? texto(campana(x, promedios(await ctx.fuente.clientes()), objetivo)) : error(`No existe el segmento ${segmento_id}.`);
  }));

  // ---- resources ----
  const json = (uri: URL, o: unknown) => ({ contents: [{ uri: uri.href, mimeType: "application/json", text: JSON.stringify(o, null, 2) }] });
  s.registerResource("variables", "marketing://variables", { description: "Variables del clustering: definición, cálculo y escalado", mimeType: "application/json" },
    async (uri) => json(uri, { variables: DEFINICIONES, escalado: "z-score por variable (media 0, desviación 1) antes de agrupar; los centroides se informan en la escala original" }));
  s.registerResource("segmentacion_actual", "marketing://segmentacion/actual", { description: "Última segmentación: k, silueta, fecha, tamaño y nombre de cada segmento", mimeType: "application/json" },
    async (uri) => { const g = ctx.estado.ultima; return json(uri, g ? { id: g.id, k: g.k, silueta: g.silueta, fecha: g.fecha, segmentos: g.segmentos.map((x) => ({ id: x.id, nombre: x.nombre, tamano: x.tamano })) } : sinSegmentar); });
  s.registerResource("segmento", new ResourceTemplate("marketing://segmentos/{id}", { list: undefined }), { description: "Perfil completo de un segmento y su campaña propuesta", mimeType: "application/json" },
    async (uri, { id }) => {
      const g = ctx.estado.ultima, x = g?.segmentos[Number(id)];
      if (!g || !x) return json(uri, g ? `No existe el segmento ${id}` : sinSegmentar);
      return json(uri, { ...x, campana: campana(x, promedios(await ctx.fuente.clientes())) });
    });
  s.registerResource("modelo_abandono", "marketing://modelos/abandono", { description: "Ficha del modelo de abandono: clasificador, fecha de corte, horizonte, umbral y métricas", mimeType: "application/json" },
    async (uri) => { const m = ctx.modelos.abandono; return json(uri, { ...ctx.modelos.versionAbandono, horizonte_dias: m.horizonte_dias, umbral: m.umbral, metricas_prueba: m.metricas, variables: m.variables, importancia: m.importancia }); });
  s.registerResource("reglas_asociacion", "marketing://reglas-asociacion", { description: "Reglas principales con soporte, confianza y lift, y los mínimos usados", mimeType: "application/json" },
    async (uri) => json(uri, { modelo: ctx.modelos.versionReglas, evaluacion: ctx.modelos.metricasReglas, reglas: ctx.modelos.reglas.reglas.slice(0, 20).map((r) => ({ si_compra: r.antecedente.nombre, tambien: r.consecuente.nombre, soporte: r.soporte, confianza: r.confianza, lift: r.lift })) }));

  // ---- prompts ----
  const mensaje = (t: string) => ({ messages: [{ role: "user" as const, content: { type: "text" as const, text: t } }] });
  s.registerPrompt("plan_de_campanas", { description: "Arma el plan de campañas del mes", argsSchema: { mes: z.string() } },
    ({ mes }) => mensaje(`Arma el plan de campañas de ${mes}: 1) usa evaluar_k y explica qué k elegirías; 2) ejecuta segmentar_clientes con ese k; 3) describe cada segmento con describir_segmento; 4) propone una campaña por segmento con proponer_campana. Cierra con una tabla de segmento, objetivo, canal y descuento.`));
  s.registerPrompt("explicar_segmentacion", { description: "Explica la segmentación a un gerente, sin jerga" },
    () => mensaje("Con la segmentación actual (consulta marketing://segmentacion/actual y describir_segmento), explica a un gerente, sin jerga, por qué se eligió ese número de grupos y qué distingue a cada uno. Si no hay segmentación, ejecuta primero evaluar_k y segmentar_clientes."));
  s.registerPrompt("plan_de_retencion", { description: "Campaña de retención", argsSchema: { segmento_id: z.string().optional() } },
    ({ segmento_id }) => mensaje(`Arma una campaña de retención${segmento_id ? ` para el segmento ${segmento_id}` : ""}: usa clientes_en_riesgo${segmento_id ? ` con segmento_id=${segmento_id}` : ""}, describe el segmento con describir_segmento y propone la campaña con proponer_campana. Indica la versión del modelo y su fecha de corte.`));
  return s;
}
