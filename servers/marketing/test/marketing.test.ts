import jwt from "jsonwebtoken";
import type { AddressInfo } from "node:net";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { ClienteFila, FuenteDatos } from "../src/datos.js";
import { crearServidorHttp } from "../src/http.js";
import { Modelos } from "../src/modelos.js";
import { agrupar, escalar, evaluarK, nombrar, segmentar, silueta } from "../src/segmentos.js";

const SECRETO = "s".repeat(32);
process.env.JWT_SECRET = SECRETO;

// tres grupos claros: dormidos, frecuentes de alto valor y ocasionales
function clientes(): ClienteFila[] {
  const g = [
    { recencia: 150, frecuencia: 5, monto: 300, uso_promos: 0.1, n_categorias: 2 },
    { recencia: 5, frecuencia: 60, monto: 5000, uso_promos: 0.1, n_categorias: 8 },
    { recencia: 40, frecuencia: 20, monto: 1200, uso_promos: 0.4, n_categorias: 5 },
  ];
  return Array.from({ length: 90 }, (_, i) => {
    const b = g[i % 3], r = ((i * 37) % 10) / 100;
    return { cliente_id: i + 1, recencia: b.recencia * (1 + r), frecuencia: b.frecuencia * (1 + r), monto: b.monto * (1 + r),
      uso_promos: b.uso_promos, n_categorias: b.n_categorias, sucursal_habitual: (i % 4) + 1, categoria_top: ["analgésico", "vitaminas", "antigripal"][i % 3], afiliado: i % 2 === 0 };
  });
}
const fuente: FuenteDatos = { clientes: async () => clientes(), disponibilidad: async () => null };
const token = (rol: string, extra: object = {}, secreto = SECRETO) =>
  jwt.sign({ sub: "t", rol, cliente_id: rol === "cliente" ? 15 : null, sucursal_id: null, ...extra }, secreto, { algorithm: "HS256", expiresIn: 300 });

let servidor: ReturnType<typeof crearServidorHttp>, url: string;
beforeAll(async () => {
  const modelos = await Modelos.cargar();
  servidor = crearServidorHttp({ fuente, modelos, estado: { contador: 0 } });
  await new Promise<void>((ok) => servidor.listen(0, ok));
  url = `http://localhost:${(servidor.address() as AddressInfo).port}/mcp`;
});
afterAll(() => { servidor.close(); });

async function conectar(rol: string) {
  const c = new Client({ name: "prueba", version: "1" });
  await c.connect(new StreamableHTTPClientTransport(new URL(url), { requestInit: { headers: { Authorization: `Bearer ${token(rol)}` } } }));
  return c;
}
const dato = async (c: Client, name: string, args: Record<string, unknown> = {}) => {
  const r = (await c.callTool({ name, arguments: args })) as { isError?: boolean; content: { text: string }[] };
  return { error: !!r.isError, texto: r.content[0].text, json: () => JSON.parse(r.content[0].text) };
};

describe("autenticación", () => {
  const post = (h: Record<string, string>) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream", ...h }, body: "{}" });
  it("rechaza sin token, con token alterado, con otro secreto y vencido", async () => {
    expect((await post({})).status).toBe(401);
    expect((await post({ Authorization: `Bearer ${token("gerente").slice(0, -3)}abc` })).status).toBe(401);
    expect((await post({ Authorization: `Bearer ${token("gerente", {}, "o".repeat(32))}` })).status).toBe(401);
    expect((await post({ Authorization: `Bearer ${jwt.sign({ sub: "t", rol: "gerente", exp: 1 }, SECRETO)}` })).status).toBe(401);
    expect((await post({ Authorization: `Bearer ${token("superusuario")}` })).status).toBe(401);
  });
  it("rechaza un origen no permitido", async () => {
    expect((await post({ Authorization: `Bearer ${token("gerente")}`, Origin: "http://malo.example" })).status).toBe(403);
  });
});

describe("capacidades por rol", () => {
  it("el gerente recibe 8 tools, 5 resources (3 + plantilla) y 3 prompts", async () => {
    const c = await conectar("gerente");
    expect((await c.listTools()).tools).toHaveLength(8);
    expect((await c.listResources()).resources).toHaveLength(4);
    expect((await c.listResourceTemplates()).resourceTemplates).toHaveLength(1);
    expect((await c.listPrompts()).prompts).toHaveLength(3);
    await c.close();
  });
  it.each(["cliente", "farmaceutico"])("%s solo recibe productos_relacionados", async (rol) => {
    const c = await conectar(rol);
    expect((await c.listTools()).tools.map((t) => t.name)).toEqual(["productos_relacionados"]);
    await expect(c.listResources()).rejects.toThrow(); // sin resources ni prompts para este rol
    await expect(c.listPrompts()).rejects.toThrow();
    expect((await c.callTool({ name: "evaluar_k", arguments: {} })) as { isError?: boolean }).toMatchObject({ isError: true });
    await c.close();
  });
});

describe("tools del gerente", () => {
  it("evaluar_k devuelve codo, silueta y un k sugerido; segmentar usa el k pedido", async () => {
    const c = await conectar("gerente");
    const e = (await dato(c, "evaluar_k", { k_min: 2, k_max: 6 })).json();
    expect(e.tabla).toHaveLength(5);
    expect(e.k_sugerido).toBe(3); // los datos tienen 3 grupos claros
    const s = (await dato(c, "segmentar_clientes", { k: 3 })).json();
    expect(s.segmentos.map((x: { tamano: number }) => x.tamano)).toEqual([30, 30, 30].sort());
    expect(s.silueta).toBeGreaterThan(0.5);
    expect((await dato(c, "segmentar_clientes", { k: 1 })).error).toBe(true);
    const nombres = s.segmentos.map((x: { nombre: string }) => x.nombre);
    expect(nombres).toContain("Dormidos en pausa");
    const camp = (await dato(c, "proponer_campana", { segmento_id: 0 })).json();
    expect(camp).toHaveProperty("mensaje");
    expect((await dato(c, "segmento_de_cliente", { cliente_id: 1 })).json()).toHaveProperty("nombre");
    await c.close();
  });
  it("riesgo_abandono ejecuta el modelo ONNX e indica versión y fecha de corte", async () => {
    const c = await conectar("gerente");
    const r = (await dato(c, "riesgo_abandono", { cliente_id: 1 })).json();
    expect(r.probabilidad_abandono).toBeGreaterThanOrEqual(0);
    expect(r.modelo).toHaveProperty("fecha_corte");
    expect(r.variables_que_mas_pesan).toHaveLength(3);
    expect((await dato(c, "riesgo_abandono", { cliente_id: 99999 })).error).toBe(true);
    const lista = (await dato(c, "clientes_en_riesgo", { n: 5 })).json();
    expect(lista.clientes.length).toBeLessThanOrEqual(5);
    lista.clientes.forEach((x: { probabilidad_abandono: number }) => expect(x.probabilidad_abandono).toBeGreaterThanOrEqual(lista.umbral));
    await c.close();
  });
});

describe("productos_relacionados", () => {
  it("al cliente nunca le recomienda productos con receta ni agotados", async () => {
    const m = await Modelos.cargar();
    const prohibidos = new Set(m.reglas.reglas.flatMap((r) => [r.antecedente, r.consecuente]).concat(m.reglas.mas_vendidos).filter((f) => f.requiere_receta || !f.disponible).map((f) => f.nombre));
    const c = await conectar("cliente");
    for (const f of m.reglas.mas_vendidos) {
      const r = (await dato(c, "productos_relacionados", { producto: f.nombre, n: 20 })).json();
      for (const rel of r.relacionados ?? []) expect(prohibidos.has(rel.producto)).toBe(false);
    }
    const r = (await dato(c, "productos_relacionados", { producto: "Antigripal" })).json();
    expect(r.relacionados.length).toBeGreaterThan(0);
    expect((await dato(c, "productos_relacionados", { producto: "no existe" })).json().encontrado).toBe(false);
    await c.close();
  });
});

describe("K-means", () => {
  it("la silueta es alta con grupos separados y escalar centra los datos", () => {
    const x = escalar(clientes().map((f) => [f.recencia, f.monto])).x;
    const r = agrupar(x, 3);
    expect(silueta(x, r.grupos)).toBeGreaterThan(0.6);
    expect(Math.abs(x.reduce((s, f) => s + f[0], 0))).toBeLessThan(1e-6);
  });
  it("es reproducible y evaluarK sugiere el k verdadero", () => {
    expect(evaluarK(clientes(), 2, 5).k_sugerido).toBe(3);
    expect(segmentar(clientes(), 3).silueta).toBe(segmentar(clientes(), 3).silueta);
  });
  it("nombra segmentos por su perfil", () => {
    expect(nombrar({ recencia: 1, frecuencia: -1 })).toBe("Dormidos en pausa");
    expect(nombrar({ frecuencia: 1, monto: 1 })).toBe("Frecuentes de alto valor");
  });
});
