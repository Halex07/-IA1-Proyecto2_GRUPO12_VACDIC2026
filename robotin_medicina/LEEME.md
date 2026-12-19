# Robotin - Medicina (Prolog)

## Archivos
- `medicina.pl`: punto de entrada y carga de archivos.
- `pacientes.pl`: pacientes de demostracion y datos por consulta.
- `enfermedades.pl`: perfiles y criterios de enfermedades.
- `diagnostico.pl`: compatibilidad, exclusiones, puntuacion y contradicciones.
- `seguridad.pl`: alergias, contraindicaciones y signos de alarma.
- `interacciones.pl`: deteccion bidireccional de interacciones.
- `recomendaciones.pl`: catalogo academico y seleccion de candidatos.
- `explicaciones.pl`: justificaciones del razonamiento.

## Ejecutar
Desde esta carpeta: `swipl -s medicina.pl`
Luego: `?- informe_caso(caso_fiebre).` o `?- run_tests.`


`limpiar_consulta(Caso)` elimina solo evidencias, antecedentes, declaraciones y
resultados de prueba de ese caso; no borra los hechos de conocimiento ni los demas
pacientes. No hay inicializacion automatica de datos al cargar el servidor MCP.
