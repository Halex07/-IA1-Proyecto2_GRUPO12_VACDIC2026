-- Servicios y horarios de atención (los servicios con cita tienen su propio horario).
-- Ejecutar como dueño, después de citas.sql. Sucursales: 1 Zona 1, 2 Zona 10, 3 Quetzaltenango, 4 Escuintla.
INSERT INTO servicio (id, nombre, duracion_min) VALUES
  (1, 'Vacunación', 30),
  (2, 'Toma de presión', 15),
  (3, 'Prueba de glucosa', 15),
  (4, 'Asesoría farmacéutica', 20)
ON CONFLICT (id) DO NOTHING;

-- Lunes a viernes 08:00-17:00 y sábado 08:00-12:00; la vacunación solo en Zona 1 y Quetzaltenango.
INSERT INTO horario_atencion (servicio_id, sucursal_id, dia_semana, abre, cierra)
SELECT s.id, su.id, d.dia, '08:00', CASE WHEN d.dia = 6 THEN '12:00'::time ELSE '17:00'::time END
FROM servicio s
CROSS JOIN (VALUES (1),(2),(3),(4)) AS su(id)
CROSS JOIN generate_series(1, 6) AS d(dia)
WHERE s.id <> 1 OR su.id IN (1, 3)
ON CONFLICT DO NOTHING;
SELECT setval('servicio_id_seq', 4);
