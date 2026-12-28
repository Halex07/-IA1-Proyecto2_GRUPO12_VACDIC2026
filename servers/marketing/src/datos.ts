import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { tokenServicio } from "./auth.js";

export interface ClienteFila {
  cliente_id: number;
  recencia: number; // días desde la última compra hasta la última venta de los datos
  frecuencia: number;
  monto: number;
  uso_promos: number; // fracción de líneas compradas con descuento
  n_categorias: number;
  sucursal_habitual: number;
  categoria_top: string;
  afiliado: boolean;
}

/** De dónde salen los datos: en producción, el servidor MCP de Base de datos; en pruebas, una lista fija. */
export interface FuenteDatos {
  clientes(): Promise<ClienteFila[]>;
  disponibilidad(): Promise<Map<number, boolean> | null>;
}

const SQL_CLIENTES = (limite: number, desde: number) => `
WITH l AS (
  SELECT v.cliente_id, v.venta_id, v.fecha, v.sucursal_id, p.categoria,
         d.cantidad * d.precio_unitario * (1 - d.descuento / 100.0) AS monto, (d.descuento > 0)::int AS promo
  FROM farmacia.venta v JOIN farmacia.detalle_venta d USING (venta_id) JOIN farmacia.producto p USING (producto_id)
  WHERE v.cliente_id IS NOT NULL),
g AS (SELECT cliente_id, max(fecha) AS ultima, count(DISTINCT venta_id) AS frecuencia, sum(monto) AS monto,
             avg(promo) AS uso_promos, count(DISTINCT categoria) AS n_categorias FROM l GROUP BY 1),
s AS (SELECT DISTINCT ON (cliente_id) cliente_id, sucursal_id AS sucursal_habitual
      FROM (SELECT cliente_id, sucursal_id, count(*) AS n FROM l GROUP BY 1, 2) t ORDER BY cliente_id, n DESC, sucursal_id),
c AS (SELECT DISTINCT ON (cliente_id) cliente_id, categoria AS categoria_top
      FROM (SELECT cliente_id, categoria, sum(monto) AS m FROM l GROUP BY 1, 2) t ORDER BY cliente_id, m DESC)
SELECT g.cliente_id,
       EXTRACT(EPOCH FROM ((SELECT max(fecha) FROM farmacia.venta) - g.ultima)) / 86400.0 AS recencia,
       g.frecuencia, g.monto, g.uso_promos, g.n_categorias, s.sucursal_habitual, c.categoria_top,
       cl.afiliado_lealtad AS afiliado
FROM g JOIN s USING (cliente_id) JOIN c USING (cliente_id) JOIN farmacia.cliente cl USING (cliente_id)
ORDER BY g.cliente_id LIMIT ${limite} OFFSET ${desde}`;

export class FuenteBD implements FuenteDatos {
  constructor(private url = process.env.BD_MCP_URL ?? "http://localhost:8004/mcp") {}

  private async consultar(sql: string): Promise<Record<string, unknown>[]> {
    const cliente = new Client({ name: "marketing", version: "1.0.0" });
    const transporte = new StreamableHTTPClientTransport(new URL(this.url), {
      requestInit: { headers: { Authorization: `Bearer ${tokenServicio()}` } },
    });
    await cliente.connect(transporte);
    try {
      const r = (await cliente.callTool({ name: "consultar", arguments: { sql, limite: 500 } })) as {
        isError?: boolean;
        structuredContent?: { columnas: string[]; filas: unknown[][] };
        content?: { type: string; text?: string }[];
      };
      if (r.isError) throw new Error(`Base de datos: ${r.content?.[0]?.text ?? "error"}`);
      const t = r.structuredContent ?? JSON.parse(r.content![0].text!);
      return t.filas.map((f: unknown[]) => Object.fromEntries(t.columnas.map((c: string, i: number) => [c, f[i]])));
    } finally {
      await cliente.close();
    }
  }

  async clientes(): Promise<ClienteFila[]> {
    const todos: Record<string, unknown>[] = [];
    for (let desde = 0; ; desde += 500) {
      const pagina = await this.consultar(SQL_CLIENTES(500, desde));
      todos.push(...pagina);
      if (pagina.length < 500) break;
    }
    return todos.map((f) => ({
      cliente_id: Number(f.cliente_id), recencia: Number(f.recencia), frecuencia: Number(f.frecuencia), monto: Number(f.monto),
      uso_promos: Number(f.uso_promos), n_categorias: Number(f.n_categorias), sucursal_habitual: Number(f.sucursal_habitual),
      categoria_top: String(f.categoria_top), afiliado: f.afiliado === true || f.afiliado === "true" || f.afiliado === "t",
    }));
  }

  async disponibilidad(): Promise<Map<number, boolean> | null> {
    try {
      const filas = await this.consultar("SELECT producto_id, sum(existencias) AS total FROM farmacia.v_inventario GROUP BY 1");
      return new Map(filas.map((f) => [Number(f.producto_id), Number(f.total) > 0]));
    } catch {
      return null; // si la base no responde se usan las marcas guardadas con las reglas
    }
  }
}
