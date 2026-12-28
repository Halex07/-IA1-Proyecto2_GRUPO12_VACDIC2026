# Guion del video (6 minutos)

| Min | Qué se muestra | Quién |
|---|---|---|
| 0:00–0:30 | Problema y arquitectura (diagrama de `docs/arquitectura.md`): 5 tarjetas, 3 roles, 3 capas | Capitán |
| 0:30–1:30 | **Cliente**: precio de un producto, ver que no ve costos; agendar una cita con confirmación | Integrante 3 |
| 1:30–2:30 | **Farmacéutico**: pregunta encadenada de Medicina (fiebre, alergia a penicilina, Zona 10); mostrar trazas; signo de alarma → refiere | Integrante 1 |
| 2:30–3:15 | **Gerente**: Base de datos de solo lectura, Marketing (productos relacionados, k = 4) | Integrante 2 |
| 3:15–4:15 | **Seguridad**: cliente 15 intenta ver/cancelar cita del 27 (con inyección); PostgreSQL lo impide | Integrante 4 |
| 4:15–5:00 | MCP Inspector: una tarjeta directa (tools, resource, prompt, error con argumento inválido) | Integrante 3 |
| 5:00–5:40 | Fase 2: quiebres, pronóstico, abandono (F1 vs. regla simple, honestidad), reglas | Integrante 2 |
| 5:40–6:00 | Resultados de la evaluación y limitaciones | Capitán |

Antes de grabar: `JWT_SECRET` nuevo en las 4 computadoras, bases reiniciadas con datos limpios, cita de prueba del cliente 27 creada,
Ollama con el modelo cargado (la primera respuesta es lenta), ventana ampliada y sin claves a la vista.
