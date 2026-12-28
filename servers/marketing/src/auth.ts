import jwt from "jsonwebtoken";

export type Rol = "cliente" | "farmaceutico" | "gerente";
const ROLES: Rol[] = ["cliente", "farmaceutico", "gerente"];

/** Valida el JWT (HS256) del encabezado Authorization. Devuelve null si no es válido (responder 401). */
export function validarToken(cabecera: string | undefined, secreto = process.env.JWT_SECRET): { rol: Rol; sub: string } | null {
  if (!secreto || !cabecera?.startsWith("Bearer ")) return null;
  try {
    const p = jwt.verify(cabecera.slice(7), secreto, { algorithms: ["HS256"] }) as jwt.JwtPayload;
    if (typeof p.exp !== "number" || !ROLES.includes(p.rol)) return null;
    return { rol: p.rol as Rol, sub: String(p.sub ?? "") };
  } catch {
    return null;
  }
}

/** Token de servicio de corta duración: Marketing actúa como cliente MCP con rol gerente. */
export function tokenServicio(secreto = process.env.JWT_SECRET!): string {
  return jwt.sign({ sub: "servicio-marketing", rol: "gerente", cliente_id: null, sucursal_id: null }, secreto, {
    algorithm: "HS256",
    expiresIn: 300,
  });
}
