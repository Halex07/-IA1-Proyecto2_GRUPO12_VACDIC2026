# Tarjeta de Citas (Python + Google Calendar + PostgreSQL) · puerto 8005

Única tarjeta que **modifica datos**. La cita se guarda en dos lugares:
- **Base de Citas** (PostgreSQL, fuente de verdad del dueño de cada cita; `db/citas.sql` + `db/citas_datos.sql`).
- **Google Calendar** (la agenda que ve el personal): un calendario por sucursal, zona `America/Guatemala`.

| Archivo | Qué hace |
|---|---|
| `servidor.py` | 3 aplicaciones MCP (una por rol) + enrutador que valida token/origen (401/403) |
| `servicio.py` | Casos de uso: validar, comprobar disponibilidad (base + Google), insertar y crear evento en una transacción |
| `db.py` | Conexión como `robotin_citas`; `SET LOCAL app.rol/app.cliente_id/app.sucursal_id` en cada transacción |
| `calendario.py` | `CalendarioGoogle` (cuenta de servicio) y `CalendarioSimulado` (pruebas y demostración) |
| `reglas.py` | Reglas puras: sucursales, horarios, plazo de cancelación (2 h), 90 días máximo |

## Capacidades por rol (el servidor solo ofrece lo de cada rol)
| Rol | Tools | Resources | Prompts |
|---|---|---|---|
| cliente | listar_servicios, consultar_disponibilidad, agendar_cita, mis_citas, cancelar_cita | servicios, politica-cancelacion | agendar_guiado |
| farmacéutico | listar_servicios, consultar_disponibilidad, agendar_cita (con cliente_id), cancelar_cita, agenda_sucursal, registrar_asistencia | servicios, politica-cancelacion, agenda/{sucursal}/{fecha} | agendar_guiado, resumen_agenda |
| gerente | listar_servicios, consultar_disponibilidad, agenda_sucursal | los tres | resumen_agenda |

La tool `agendar_cita` del rol cliente **no tiene** parámetro `cliente_id`: el cliente es siempre el del token.
En `citas://agenda/{sucursal}/{fecha}` escriba la sucursal sin espacios (`zona1`, `zona10`, `quetzaltenango`, `escuintla`) o su número.

## Cómo se agenda (una transacción)
1. Valida servicio, sucursal, fecha futura (≤ 90 días) y horario de atención (inicios cada `duración` minutos desde la apertura).
2. Consulta ocupados en la base (`ocupados()`, sin revelar de quién) y en Google (`freebusy`).
3. `INSERT` en `cita`: la restricción `EXCLUDE USING gist` impide la doble reserva aunque dos clientes lleguen a la vez.
4. Crea el evento en Google (propiedad privada `cita_id`) y guarda su id. Si Google falla, **rollback**: no queda cita a medias.

## Puesta en marcha
```powershell
# 1. Base de Citas (puerto 5434)
$env:CITAS_OWNER_PASSWORD="..."; $env:CITAS_APP_PASSWORD="..."
docker compose -f docker-compose.citas.yml up -d

# 2. Demostración SIN Google (calendario en memoria)
$env:JWT_SECRET="<el mismo de las demás tarjetas>"
$env:CITAS_DB_URL="postgresql://robotin_citas:$($env:CITAS_APP_PASSWORD)@localhost:5434/citas"
$env:CALENDARIO_SIMULADO="1"
python -m servers.citas.servidor

# 3. Con Google Calendar (solo el integrante 3 guarda las credenciales; NUNCA en el repositorio)
$env:GOOGLE_CREDENCIALES="C:\secretos\robotin-citas.json"
$env:GOOGLE_CALENDARIOS='{"1":"<id calendario Zona 1>","2":"<id Zona 10>","3":"<id Quetzaltenango>","4":"<id Escuintla>"}'
Remove-Item Env:CALENDARIO_SIMULADO
python -m servers.citas.servidor
```
Pasos en Google: crear un proyecto en Google Cloud → habilitar *Google Calendar API* → crear una **cuenta de servicio** y descargar su
clave JSON → en Google Calendar crear un calendario por sucursal (zona horaria *America/Guatemala*) → *Compartir con personas*: el
correo de la cuenta de servicio con permiso **«Hacer cambios en eventos»** → copiar el *ID del calendario* de cada uno (Configuración → Integrar calendario).
Sin calendario configurado para una sucursal, esa sucursal responde «no tiene calendario configurado».

## Pruebas
```powershell
# Las pruebas crean y borran su propia base «citas_prueba_<pid>»; nunca tocan la real.
$env:CITAS_ADMIN_URL="postgresql://duenio:$($env:CITAS_OWNER_PASSWORD)@localhost:5434/postgres"
# CITAS_APP_PASSWORD debe ser la clave real de robotin_citas (ya definida arriba)
python -m pytest tests/test_citas.py -q
```
