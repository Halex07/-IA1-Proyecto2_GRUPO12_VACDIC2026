# Tarjeta de Medicina (Python + SWI-Prolog) · puerto 8001

Sistema experto del Proyecto 1 (`conocimiento.pl`) expuesto por MCP. **Toda la lógica clínica está en Prolog**
(`conocimiento.pl` + `interfaz.pl`); `servidor.py`/`servicio.py` solo traducen entre MCP y Prolog.

| Archivo | Qué hace |
|---|---|
| `conocimiento.pl` | Base del Proyecto 1 (secciones 1-23, sin cambios de lógica) + sección 24 «PY2» con las extensiones |
| `interfaz.pl` | Predicados `robotin_*` que usa el servidor y que devuelven JSON |
| `prolog.py` | Ejecuta Prolog con **janus** o con **swipl como subproceso** (`PROLOG_BACKEND=auto\|janus\|subprocess`) |
| `servicio.py` | Una función por tool: valida entradas, arma el objetivo de Prolog, pide existencias a Base de datos |
| `servidor.py` | Servidor MCP (Streamable HTTP, sin estado) con las 5 tools, 3 resources y 2 prompts |
| `auth.py` | JWT HS256: 401 sin token válido, 403 por origen o rol (solo farmacéutico y gerente) |
| `existencias.py` | Cliente MCP hacia Base de datos (`consultar` sobre `v_inventario`) con token de servicio de rol farmacéutico |

## Reglas de seguridad (en Prolog, no en el prompt)
1. Signo de alarma → `referir_obj` devuelve `emergencias` o `medico` y `recomendar_medicamento` no recomienda nada.
2. `medicamento_seguro/3` exige `\+ medicamento_no_seguro/3` (alergia, contraindicación, interacción con lo que toma, edad, embarazo).
3. Dosis: solo las de `dosis_referencia/2` (adultos, sin embarazo, etiqueta de venta libre). Si no existe: «No disponible».
4. Entradas fuera de rango (edad 0-120, peso 2-300 kg, embarazo coherente con la edad) → mensaje claro.

## Variables de entorno
`JWT_SECRET` (obligatoria), `BASEDATOS_URL` (por defecto `http://localhost:8004/mcp`), `PUERTO` (8001),
`ORIGENES_PERMITIDOS` (por defecto `http://localhost:6274`), `SWIPL` (ruta de swipl), `PROLOG_BACKEND`.

## Ejecutar y probar
```powershell
winget install SWI-Prolog.SWI-Prolog        # y abrir una terminal nueva
$env:JWT_SECRET = "<el mismo de las demás tarjetas>"
python -m servers.medicina.servidor          # http://localhost:8001/mcp
npx.cmd @modelcontextprotocol/inspector      # Transport: Streamable HTTP, URL http://localhost:8001/mcp
#   Authentication > Custom Headers: Authorization = Bearer <token farmacéutico o gerente>
python -m pytest tests/test_medicina.py -q
```
