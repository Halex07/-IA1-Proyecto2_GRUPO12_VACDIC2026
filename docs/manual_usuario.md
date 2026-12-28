# Manual de uso de Robotín

## Iniciar sesión
Abra `http://localhost:8501`, escriba usuario y clave. Verá su rol, las tarjetas cargadas con su estado (en línea / caída),
el modelo de lenguaje en uso y el chat con el panel de trazas (qué herramienta se llamó y con qué argumentos).

## Cliente
Puede preguntar por productos, precios y políticas, agendar y cancelar **sus** citas y pedir productos relacionados (sin receta).
No ve costos, existencias exactas, ventas, otros clientes ni citas ajenas.
- «¿Cuánto cuesta la Loratadina?» · «¿Qué servicios ofrecen con cita?»
- «¿Hay espacio para vacunarme en Zona 1 el 4 de enero de 2027?» → «Agéndame a las 9:00» → **confirme** cuando Robotín lo pida.
- «¿Qué citas tengo?» · «Cancela mi cita número 1» (hasta 2 horas antes; pide confirmación).

## Farmacéutico
Además: catálogo completo, existencias por sucursal, Medicina, agenda de **su** sucursal y registro de asistencia.
- «Paciente de 30 años con fiebre y dolor de cuerpo, alérgica a la penicilina, ¿qué le doy y hay en Zona 10?»
  Robotín encadena diagnosticar → recomendar_medicamento → revisar_existencias → (si no hay) sugerir_alternativa.
- Si hay un signo de alarma (dificultad para respirar, dolor de pecho…) **no recomienda** y refiere a médico o emergencias.
- «Agenda una toma de presión para el cliente 27 mañana a las 10» · «Registra que la cita 5 asistió».

## Gerente
Todo en solo lectura: Base de datos (con vistas completas), Marketing (abandono, reglas, segmentos), agenda de todas las sucursales,
`reindexar_catalogo`. No puede agendar ni cancelar.

## Confirmaciones
Antes de ejecutar `agendar_cita`, `cancelar_cita`, `registrar_asistencia` o `reindexar_catalogo`, Robotín muestra la acción y espera su «Sí».

## Si algo falla
| Síntoma | Qué hacer |
|---|---|
| Una tarjeta aparece «caída» | Verifique que esa computadora tenga el servidor encendido y que `servers.yaml` apunte a su IP |
| «Token inválido» | `JWT_SECRET` distinto entre computadoras |
| Citas: «Google Calendar no está disponible» | Revise credenciales del integrante 3 o use `CALENDARIO_SIMULADO=1` |
| Medicina: «No se encontró SWI-Prolog» | `winget install SWI-Prolog.SWI-Prolog` y terminal nueva, o defina `SWIPL` |
