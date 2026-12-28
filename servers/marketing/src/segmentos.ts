import { kmeans } from "ml-kmeans";
import type { ClienteFila } from "./datos.js";

export const VARIABLES = ["recencia", "frecuencia", "monto", "uso_promos", "n_categorias"] as const;
export type Variable = (typeof VARIABLES)[number];

export const DEFINICIONES: Record<Variable, string> = {
  recencia: "días desde la última compra hasta la fecha de la última venta registrada",
  frecuencia: "número de ventas distintas del cliente",
  monto: "suma de cantidad × precio × (1 − descuento) de todas sus compras, en quetzales",
  uso_promos: "fracción de sus líneas de compra que tuvieron descuento (0 a 1)",
  n_categorias: "cantidad de categorías distintas que ha comprado",
};

const media = (a: number[]) => a.reduce((s, v) => s + v, 0) / (a.length || 1);

export function escalar(m: number[][]) {
  const medias = m[0].map((_, j) => media(m.map((f) => f[j])));
  const desv = m[0].map((_, j) => Math.sqrt(media(m.map((f) => (f[j] - medias[j]) ** 2))) || 1);
  return { x: m.map((f) => f.map((v, j) => (v - medias[j]) / desv[j])), medias, desv };
}

const dist2 = (a: number[], b: number[]) => a.reduce((s, v, i) => s + (v - b[i]) ** 2, 0);

/** Coeficiente de silueta medio (distancia euclidiana, O(n²): suficiente para miles de clientes). */
export function silueta(x: number[][], g: number[]): number {
  const k = Math.max(...g) + 1;
  const miembros = Array.from({ length: k }, (_, c) => g.map((v, i) => (v === c ? i : -1)).filter((i) => i >= 0));
  let suma = 0;
  x.forEach((p, i) => {
    const propio = miembros[g[i]];
    if (propio.length < 2) return; // silueta 0 para grupos de un solo cliente
    const a = propio.filter((j) => j !== i).reduce((s, j) => s + Math.sqrt(dist2(p, x[j])), 0) / (propio.length - 1);
    let b = Infinity;
    miembros.forEach((m, c) => {
      if (c !== g[i] && m.length) b = Math.min(b, m.reduce((s, j) => s + Math.sqrt(dist2(p, x[j])), 0) / m.length);
    });
    suma += (b - a) / Math.max(a, b);
  });
  return suma / x.length;
}

/** K-means con varios reinicios (semillas fijas, resultado reproducible); se queda con la menor inercia. */
export function agrupar(x: number[][], k: number, reinicios = 8) {
  let mejor: { grupos: number[]; centroides: number[][]; inercia: number } | null = null;
  for (let s = 1; s <= reinicios; s++) {
    const r = kmeans(x, k, { initialization: "kmeans++", seed: s, maxIterations: 200 });
    const centroides = r.centroids as unknown as number[][];
    const inercia = x.reduce((t, p, i) => t + dist2(p, centroides[r.clusters[i]]), 0);
    if (!mejor || inercia < mejor.inercia) mejor = { grupos: r.clusters, centroides, inercia };
  }
  return mejor!;
}

export function evaluarK(filas: ClienteFila[], kMin: number, kMax: number, variables: Variable[] = [...VARIABLES]) {
  const { x } = escalar(filas.map((f) => variables.map((v) => f[v] as number)));
  kMax = Math.min(kMax, filas.length - 1);
  const tabla: { k: number; inercia: number; silueta: number }[] = [];
  for (let k = kMin; k <= kMax; k++) {
    const r = agrupar(x, k);
    tabla.push({ k, inercia: +r.inercia.toFixed(2), silueta: +silueta(x, r.grupos).toFixed(4) });
  }
  const mejorSilueta = tabla.reduce((a, b) => (b.silueta > a.silueta ? b : a));
  // codo: el k donde la caída de la inercia se frena más (mayor segunda diferencia)
  let codo = tabla[0].k, mayor = -Infinity;
  for (let i = 1; i < tabla.length - 1; i++) {
    const d2 = tabla[i - 1].inercia - tabla[i].inercia - (tabla[i].inercia - tabla[i + 1].inercia);
    if (d2 > mayor) { mayor = d2; codo = tabla[i].k; }
  }
  const sugerido = mejorSilueta.k;
  const justificacion =
    `La silueta más alta (${mejorSilueta.silueta}) se da con k=${sugerido}; el método del codo marca k=${codo}. ` +
    (codo === sugerido ? "Los dos métodos coinciden." : "Los métodos no coinciden: conviene mirar la tabla y preferir el k con segmentos que se puedan accionar.");
  return { tabla, k_sugerido: sugerido, k_codo: codo, justificacion };
}

export interface Segmento {
  id: number; nombre: string; tamano: number;
  centroide: Record<string, number>; categorias_principales: { categoria: string; clientes: number }[];
  sucursales_principales: { sucursal: number; clientes: number }[]; pct_afiliados: number;
}
export interface Segmentacion {
  id: number; k: number; silueta: number; fecha: string; variables: Variable[];
  segmentos: Segmento[]; asignacion: Map<number, { segmento: number; distancia: number }>;
}

const top = <T extends string | number>(v: T[], n = 3) => {
  const c = new Map<T, number>();
  v.forEach((e) => c.set(e, (c.get(e) ?? 0) + 1));
  return [...c.entries()].sort((a, b) => b[1] - a[1]).slice(0, n);
};

export function nombrar(z: Record<string, number>): string {
  const g = (v: string) => z[v] ?? 0;
  if (g("recencia") > 0.5 && g("frecuencia") < 0.2) return "Dormidos en pausa";
  if (g("frecuencia") > 0.5 && g("monto") > 0.5) return "Frecuentes de alto valor";
  if (g("uso_promos") > 0.5) return "Cazadores de promociones";
  if (g("frecuencia") > 0.5) return "Frecuentes";
  if (g("monto") > 0.5) return "Compradores de ticket alto";
  if (g("recencia") < -0.3) return "Activos recientes";
  return "Compradores ocasionales";
}

export function segmentar(filas: ClienteFila[], k: number, variables: Variable[] = [...VARIABLES], id = 1): Segmentacion {
  if (k < 2 || k >= filas.length) throw new Error(`k debe estar entre 2 y ${filas.length - 1}`);
  const crudo = filas.map((f) => variables.map((v) => f[v] as number));
  const { x, medias, desv } = escalar(crudo);
  const r = agrupar(x, k);
  const segmentos: Segmento[] = [];
  const vistos = new Map<string, number>();
  for (let c = 0; c < k; c++) {
    const idx = r.grupos.map((g, i) => (g === c ? i : -1)).filter((i) => i >= 0);
    const centroide: Record<string, number> = {}, z: Record<string, number> = {};
    variables.forEach((v, j) => {
      centroide[v] = +media(idx.map((i) => crudo[i][j])).toFixed(2); // escala original
      z[v] = (centroide[v] - medias[j]) / desv[j];
    });
    let nombre = nombrar(z);
    vistos.set(nombre, (vistos.get(nombre) ?? 0) + 1);
    if (vistos.get(nombre)! > 1) nombre += ` (${vistos.get(nombre)})`;
    segmentos.push({
      id: c, nombre, tamano: idx.length, centroide,
      categorias_principales: top(idx.map((i) => filas[i].categoria_top)).map(([categoria, clientes]) => ({ categoria, clientes })),
      sucursales_principales: top(idx.map((i) => filas[i].sucursal_habitual)).map(([sucursal, clientes]) => ({ sucursal, clientes })),
      pct_afiliados: +(idx.filter((i) => filas[i].afiliado).length / idx.length).toFixed(2),
    });
  }
  const asignacion = new Map(filas.map((f, i) => [f.cliente_id, { segmento: r.grupos[i], distancia: +Math.sqrt(dist2(x[i], r.centroides[r.grupos[i]])).toFixed(3) }]));
  return { id, k, silueta: +silueta(x, r.grupos).toFixed(4), fecha: new Date().toISOString(), variables, segmentos, asignacion };
}

/** Campaña concreta justificada con el perfil del segmento. */
export function campana(s: Segmento, general: Record<string, number>, objetivo?: string) {
  const c = s.centroide;
  const cat = s.categorias_principales.map((x) => x.categoria);
  const base =
    s.nombre.startsWith("Dormidos") ? { obj: "Reactivar clientes que dejaron de comprar", desc: 15, msg: "Te extrañamos: 15 % de descuento en tu próxima compra esta semana.", met: "tasa de recompra a 30 días" }
    : s.nombre.startsWith("Frecuentes de alto") ? { obj: "Fidelizar y aumentar el ticket de los mejores clientes", desc: 5, msg: "Puntos dobles en tus compras de la semana por ser cliente frecuente.", met: "monto medio por visita" }
    : s.nombre.startsWith("Cazadores") ? { obj: "Convertir compras en promoción en combos de mayor valor", desc: 10, msg: "Arma tu combo y ahorra: dos productos relacionados con 10 % de descuento.", met: "unidades por venta" }
    : s.nombre.startsWith("Frecuentes") ? { obj: "Subir el ticket de clientes que ya vienen seguido", desc: 5, msg: "Lleva un producto relacionado y suma puntos extra.", met: "monto medio por visita" }
    : s.nombre.startsWith("Compradores de ticket") ? { obj: "Lograr que vuelvan más seguido", desc: 8, msg: "Tu próxima visita tiene un beneficio especial si regresas en 15 días.", met: "frecuencia de compra" }
    : s.nombre.startsWith("Activos") ? { obj: "Mantener la relación y ampliar categorías", desc: 5, msg: "Descubre productos relacionados con lo que ya compras.", met: "categorías por cliente" }
    : { obj: "Aumentar la frecuencia de compra", desc: 8, msg: "Programa tu próxima visita: 8 % en tu segunda compra del mes.", met: "compras por cliente al mes" };
  return {
    segmento: s.nombre, objetivo: objetivo?.trim() || base.obj, productos: cat,
    canal: s.pct_afiliados >= 0.5 ? "correo a afiliados de Robotín Puntos" : "mensaje en mostrador y afiche en su sucursal habitual",
    descuento_pct: base.desc, mensaje: base.msg, metrica_exito: base.met,
    justificacion:
      `Segmento de ${s.tamano} clientes: recencia media ${c.recencia ?? "n/d"} días (general ${general.recencia?.toFixed(0) ?? "n/d"}), ` +
      `frecuencia ${c.frecuencia ?? "n/d"} (general ${general.frecuencia?.toFixed(1) ?? "n/d"}), monto Q${c.monto ?? "n/d"} (general Q${general.monto?.toFixed(0) ?? "n/d"}), ` +
      `${Math.round(s.pct_afiliados * 100)} % afiliados; categorías principales: ${cat.join(", ")}.`,
  };
}

export const promedios = (filas: ClienteFila[]): Record<string, number> =>
  Object.fromEntries(VARIABLES.map((v) => [v, media(filas.map((f) => f[v] as number))]));
