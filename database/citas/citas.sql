-- Proyecto 2 · Robotín · citas.sql (Base de Citas, integrante 3)
-- Ejecutar como dueño de la base:
--   psql -v ON_ERROR_STOP=1 -U postgres -d robotin_citas -f citas.sql
-- ¡Borra y vuelve a crear el esquema citas!
SET client_encoding = 'UTF8';
BEGIN;
CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;

-- Usuario del servidor MCP: no es dueño de las tablas ni superusuario.
-- La contraseña no va en el repositorio: ALTER ROLE robotin_citas PASSWORD '...';
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'robotin_citas') THEN
    CREATE ROLE robotin_citas LOGIN NOSUPERUSER NOBYPASSRLS;
  END IF;
END $$;

DROP SCHEMA IF EXISTS citas CASCADE;
CREATE SCHEMA citas;
SET search_path = citas, public;

CREATE TABLE servicio (
  servicio_id   serial PRIMARY KEY,
  nombre        text NOT NULL UNIQUE,
  duracion_min  int  NOT NULL CHECK (duracion_min > 0)
);

-- sucursal_id es el de la base de la farmacia (sin llave foránea: es otra base).
CREATE TABLE horario_atencion (
  horario_id   serial PRIMARY KEY,
  servicio_id  int  NOT NULL REFERENCES servicio,
  sucursal_id  int  NOT NULL,
  dia_semana   int  NOT NULL CHECK (dia_semana BETWEEN 1 AND 7),  -- 1 = lunes
  hora_inicio  time NOT NULL,
  hora_fin     time NOT NULL,
  CHECK (hora_fin > hora_inicio),
  UNIQUE (servicio_id, sucursal_id, dia_semana, hora_inicio)
);

CREATE TABLE cita (
  cita_id           bigserial PRIMARY KEY,
  cliente_id        int NOT NULL,
  servicio_id       int NOT NULL REFERENCES servicio,
  sucursal_id       int NOT NULL,
  inicio            timestamptz NOT NULL,
  fin               timestamptz NOT NULL,
  estado            text NOT NULL DEFAULT 'programada' CHECK (estado IN ('programada', 'cancelada')),
  asistio           boolean,                     -- NULL: sin registrar
  evento_google_id  text,
  CHECK (fin > inicio),
  CONSTRAINT cita_sin_traslape EXCLUDE USING gist
    (sucursal_id WITH =, tstzrange(inicio, fin) WITH &&) WHERE (estado = 'programada')
);

-- Identidad de la sesión: el servidor la fija desde el token en cada transacción con
--   SELECT set_config('app.rol', %s, true), set_config('app.cliente_id', %s, true),
--          set_config('app.sucursal_id', %s, true);
-- (equivale a SET LOCAL y admite parámetros). Si falta, no se ve ninguna fila.
CREATE FUNCTION rol_actual() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT current_setting('app.rol', true) $$;
CREATE FUNCTION cliente_actual() RETURNS int LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.cliente_id', true), '')::int $$;
CREATE FUNCTION sucursal_actual() RETURNS int LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.sucursal_id', true), '')::int $$;

ALTER TABLE cita ENABLE ROW LEVEL SECURITY;

CREATE POLICY cliente_ve ON cita FOR SELECT TO robotin_citas
  USING (rol_actual() = 'cliente' AND cliente_id = cliente_actual());
CREATE POLICY cliente_agenda ON cita FOR INSERT TO robotin_citas
  WITH CHECK (rol_actual() = 'cliente' AND cliente_id = cliente_actual()
              AND estado = 'programada' AND asistio IS NULL);
CREATE POLICY cliente_modifica ON cita FOR UPDATE TO robotin_citas
  USING (rol_actual() = 'cliente' AND cliente_id = cliente_actual())
  WITH CHECK (rol_actual() = 'cliente' AND cliente_id = cliente_actual());

CREATE POLICY farmaceutico_ve ON cita FOR SELECT TO robotin_citas
  USING (rol_actual() = 'farmaceutico' AND sucursal_id = sucursal_actual());
CREATE POLICY farmaceutico_agenda ON cita FOR INSERT TO robotin_citas
  WITH CHECK (rol_actual() = 'farmaceutico' AND sucursal_id = sucursal_actual()
              AND estado = 'programada' AND asistio IS NULL);
CREATE POLICY farmaceutico_modifica ON cita FOR UPDATE TO robotin_citas
  USING (rol_actual() = 'farmaceutico' AND sucursal_id = sucursal_actual())
  WITH CHECK (rol_actual() = 'farmaceutico' AND sucursal_id = sucursal_actual());

CREATE POLICY gerente_ve ON cita FOR SELECT TO robotin_citas
  USING (rol_actual() = 'gerente');

-- El cliente no registra asistencia y una cita cancelada no se reactiva.
CREATE FUNCTION validar_cambio() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.estado = 'cancelada' THEN
    RAISE EXCEPTION 'La cita ya está cancelada';
  END IF;
  IF citas.rol_actual() = 'cliente' AND NEW.asistio IS DISTINCT FROM OLD.asistio THEN
    RAISE EXCEPTION 'El cliente no puede registrar asistencia';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER cita_validar_cambio BEFORE UPDATE ON cita
  FOR EACH ROW EXECUTE FUNCTION validar_cambio();

-- Horas ocupadas de una sucursal, sin revelar de quién son (para la disponibilidad).
CREATE FUNCTION ocupados(p_sucursal int, p_fecha date)
RETURNS TABLE (inicio timestamptz, fin timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = citas, pg_temp AS $$
  SELECT c.inicio, c.fin FROM citas.cita c
  WHERE c.sucursal_id = p_sucursal AND c.estado = 'programada'
    AND (c.inicio AT TIME ZONE 'America/Guatemala')::date = p_fecha
  ORDER BY c.inicio
$$;
REVOKE ALL ON FUNCTION ocupados(int, date) FROM PUBLIC;

GRANT USAGE ON SCHEMA citas TO robotin_citas;
GRANT SELECT ON servicio, horario_atencion, cita TO robotin_citas;
GRANT INSERT (cliente_id, servicio_id, sucursal_id, inicio, fin) ON cita TO robotin_citas;
GRANT UPDATE (estado, asistio, evento_google_id) ON cita TO robotin_citas;
GRANT USAGE ON SEQUENCE cita_cita_id_seq TO robotin_citas;
GRANT EXECUTE ON FUNCTION ocupados(int, date) TO robotin_citas;

INSERT INTO servicio (nombre, duracion_min) VALUES
  ('Vacunación', 30), ('Toma de presión', 15), ('Asesoría farmacéutica', 30);

-- Lunes a sábado, 8:00 a 17:00, en las sucursales 1 y 2.
-- Ajustar estos id si la base de la farmacia usa otros.
INSERT INTO horario_atencion (servicio_id, sucursal_id, dia_semana, hora_inicio, hora_fin)
SELECT s.servicio_id, suc, dia, '08:00', '17:00'
FROM servicio s, unnest(ARRAY[1, 2]) AS suc, generate_series(1, 6) AS dia;
COMMIT;
