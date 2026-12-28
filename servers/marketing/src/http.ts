import http from "node:http";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { validarToken } from "./auth.js";
import { construir, type Contexto } from "./servidor.js";

export function crearServidorHttp(ctx: Contexto, origenes = (process.env.ORIGINS ?? "http://localhost:6274").split(",")) {
  return http.createServer(async (req, res) => {
    const fin = (c: number, m: string) => { res.writeHead(c, { "Content-Type": "text/plain; charset=utf-8" }).end(m); };
    if (req.url !== "/mcp") return fin(404, "no encontrado");
    const origen = req.headers.origin;
    if (origen && !origenes.includes(origen)) return fin(403, "origen no permitido");
    const sesion = validarToken(req.headers.authorization);
    if (!sesion) return fin(401, "token inválido");
    if (req.method !== "POST") return fin(405, "solo POST");
    let cuerpo = "";
    for await (const parte of req) cuerpo += parte;
    // sin estado: un servidor y un transporte por solicitud, con las capacidades del rol del token
    const servidor = construir(sesion.rol, ctx);
    const transporte = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
    res.on("close", () => { void transporte.close(); void servidor.close(); });
    await servidor.connect(transporte);
    await transporte.handleRequest(req, res, cuerpo ? JSON.parse(cuerpo) : undefined);
  });
}
