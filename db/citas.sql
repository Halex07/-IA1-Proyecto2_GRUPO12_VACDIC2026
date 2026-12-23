-- Ejecutar como dueño de la base. Robotín usa robotin_citas (no es dueño).
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE servicio (
  id serial PRIMARY KEY,
  nombre text UNIQUE NOT NULL,
  duracion_min int NOT NULL CHECK (duracion_min > 0)
);
CREATE TABLE horario_atencion (
  servicio_id int REFERENCES servicio,
  sucursal_id int,
  dia_semana int CHECK (dia_semana BETWEEN 1 AND 7),  -- 1 = lunes
  abre time NOT NULL,
  cierra time NOT NULL CHECK (cierra > abre),
  PRIMARY KEY (servicio_id, sucursal_id, dia_semana)
);
CREATE TABLE cita (
  id serial PRIMARY KEY,
  cliente_id int NOT NULL,
  servicio_id int NOT NULL REFERENCES servicio,
  sucursal_id int NOT NULL,
  inicio timestamptz NOT NULL,
  fin timestamptz NOT NULL CHECK (fin > inicio),
  estado text NOT NULL DEFAULT 'agendada' CHECK (estado IN ('agendada','cancelada')),
  asistencia boolean,
  google_event_id text,
  -- impide la doble reserva aun con solicitudes simultáneas
  EXCLUDE USING gist (sucursal_id WITH =, tstzrange(inicio, fin) WITH &&)
    WHERE (estado <> 'cancelada')
);

CREATE FUNCTION app(clave text) RETURNS text LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.' || clave, true), '') $$;

ALTER TABLE cita ENABLE ROW LEVEL SECURITY;

CREATE POLICY cliente ON cita
  USING (app('rol') = 'cliente' AND cliente_id = app('cliente_id')::int)
  WITH CHECK (app('rol') = 'cliente' AND cliente_id = app('cliente_id')::int
              AND asistencia IS NULL);
CREATE POLICY farmaceutico ON cita
  USING (app('rol') = 'farmaceutico' AND sucursal_id = app('sucursal_id')::int)
  WITH CHECK (app('rol') = 'farmaceutico' AND sucursal_id = app('sucursal_id')::int);
CREATE POLICY gerente ON cita FOR SELECT USING (app('rol') = 'gerente');

-- Espacios ocupados sin revelar de quién son
CREATE FUNCTION ocupados(suc int, desde timestamptz, hasta timestamptz)
RETURNS TABLE (inicio timestamptz, fin timestamptz)
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS
$$ SELECT c.inicio, c.fin FROM cita c
   WHERE c.sucursal_id = suc AND c.estado <> 'cancelada'
     AND c.inicio < hasta AND c.fin > desde $$;

GRANT SELECT ON servicio, horario_atencion TO robotin_citas;
GRANT SELECT, INSERT ON cita TO robotin_citas;
GRANT UPDATE (estado, asistencia, google_event_id) ON cita TO robotin_citas;
GRANT USAGE ON SEQUENCE cita_id_seq TO robotin_citas;
REVOKE EXECUTE ON FUNCTION ocupados FROM PUBLIC;
GRANT EXECUTE ON FUNCTION ocupados TO robotin_citas;
