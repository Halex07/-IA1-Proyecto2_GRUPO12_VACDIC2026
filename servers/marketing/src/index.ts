import { FuenteBD } from "./datos.js";
import { crearServidorHttp } from "./http.js";
import { Modelos } from "./modelos.js";

if ((process.env.JWT_SECRET ?? "").length < 32) { console.error("JWT_SECRET debe tener al menos 32 caracteres"); process.exit(1); }
const modelos = await Modelos.cargar().catch((e) => { console.error(`No se pudieron cargar los modelos de la carpeta models/: ${e.message}`); process.exit(1); });
const puerto = Number(process.env.PORT ?? 8003);
crearServidorHttp({ fuente: new FuenteBD(), modelos, estado: { contador: 0 } }).listen(puerto, () =>
  console.log(`Marketing escuchando en :${puerto}/mcp (modelo ${modelos.abandono.version}, corte ${modelos.abandono.fecha_corte_prueba})`));
