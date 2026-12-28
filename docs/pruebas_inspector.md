# Pruebas con MCP Inspector

Abrir: `npx.cmd @modelcontextprotocol/inspector` → **Transport: Streamable HTTP** → URL de la tarjeta →
**Authentication / Custom Headers**: `Authorization` = `Bearer <token>` (¡`Bearer` + espacio + token, no el secreto!).

Generar el token y copiarlo al portapapeles (con `JWT_SECRET` definido en esa terminal):
```powershell
python -c "from robotin.token import firmar; print('Bearer '+firmar('gerente','gerente',minutos=120))" | Set-Clipboard
python -c "from robotin.token import firmar; print('Bearer '+firmar('farm.zona10','farmaceutico',sucursal_id=2,minutos=120))" | Set-Clipboard
python -c "from robotin.token import firmar; print('Bearer '+firmar('cliente15','cliente',cliente_id=15,minutos=120))" | Set-Clipboard
```

Para **cada** servidor: (1) listar tools, resources y prompts con sus esquemas, (2) una tool válida y una inválida,
(3) leer un resource, (4) obtener un prompt, (5) tomar capturas y guardarlas en `docs/capturas/`.

| Servidor | URL | Token | Tool válida | Tool inválida | Resource | Prompt |
|---|---|---|---|---|---|---|
| Medicina | `http://localhost:8001/mcp` | farmacéutico | `diagnosticar` sintomas `["fiebre","dolor de cuerpo"]`, edad 30, peso_kg 60 | `diagnosticar` con edad 300 | `medicina://signos-alarma` | `consulta_paciente` |
| Soporte | `http://localhost:8002/mcp` | cliente | `consultar_precio` «Loratadina» | `consultar_precio` de un producto inexistente | un resource de políticas | prompt de Soporte |
| Marketing | `http://localhost:8003/mcp` | gerente | `evaluar_k` | `productos_relacionados` con producto inexistente | un resource de segmentos | un prompt de Marketing |
| Base de datos | `http://localhost:8004/mcp` | farmacéutico | `consultar` `SELECT * FROM v_inventario LIMIT 5` | `consultar` `DELETE FROM producto` (debe rechazar) | `bd://vistas` | `pregunta_a_sql` |
| Citas | `http://localhost:8005/mcp` | cliente | `consultar_disponibilidad` Vacunación, Zona 1, fecha futura | `agendar_cita` con fecha pasada | `citas://politica-cancelacion` | `agendar_guiado` |

Pruebas negativas que conviene capturar: sin header → 401; token de cliente en Medicina → 403; token de cliente 27 intentando
`cancelar_cita` de una cita del cliente 15 → «No existe una cita … que usted pueda cancelar».

## Lista de capturas
- [ ] medicina_tools.png · [ ] medicina_ejecucion.png
- [ ] soporte_tools.png · [ ] soporte_ejecucion.png
- [ ] marketing_tools.png · [ ] marketing_ejecucion.png
- [ ] basedatos_tools.png · [ ] basedatos_ejecucion.png
- [ ] citas_tools.png · [ ] citas_ejecucion.png
