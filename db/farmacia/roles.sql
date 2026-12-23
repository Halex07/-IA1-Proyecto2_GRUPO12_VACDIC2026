-- Ejecutar como dueño, después de 01_esquema.sql y los datos. Requiere psql 15+.
-- Claves por variables de entorno: CLIENTE_PW, FARMACEUTICO_PW, GERENTE_PW, AUTH_PW
\set ON_ERROR_STOP on
\getenv c CLIENTE_PW
\getenv f FARMACEUTICO_PW
\getenv g GERENTE_PW
\getenv a AUTH_PW

SELECT format('CREATE ROLE %I', r) FROM unnest(ARRAY[
  'robotin_cliente','robotin_farmaceutico','robotin_gerente','robotin_auth']) r
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) \gexec
ALTER ROLE robotin_cliente LOGIN PASSWORD :'c';
ALTER ROLE robotin_farmaceutico LOGIN PASSWORD :'f';
ALTER ROLE robotin_gerente LOGIN PASSWORD :'g';
ALTER ROLE robotin_auth LOGIN PASSWORD :'a';

SET search_path = farmacia, public;

-- Existencias actuales: la foto más reciente de cada producto y sucursal
CREATE OR REPLACE VIEW v_inventario AS
SELECT DISTINCT ON (i.producto_id, i.sucursal_id)
       i.producto_id, p.nombre AS producto, p.presentacion, p.principio_activo,
       i.sucursal_id, s.nombre AS sucursal, i.existencias, i.fecha
FROM inventario i JOIN producto p USING (producto_id) JOIN sucursal s USING (sucursal_id)
ORDER BY i.producto_id, i.sucursal_id, i.fecha DESC;

CREATE OR REPLACE VIEW v_catalogo_publico AS
SELECT p.nombre AS producto, p.presentacion, p.precio_venta,
       EXISTS (SELECT 1 FROM v_inventario v
               WHERE v.producto_id = p.producto_id AND v.existencias > 0) AS disponible
FROM producto p;

CREATE OR REPLACE VIEW v_catalogo AS
SELECT p.producto_id, p.nombre AS producto, p.presentacion, p.principio_activo,
       p.categoria, l.nombre AS laboratorio, l.tipo, p.precio_venta, p.requiere_receta
FROM producto p JOIN laboratorio l USING (laboratorio_id);

REVOKE ALL ON SCHEMA farmacia FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA farmacia
  FROM PUBLIC, robotin_cliente, robotin_farmaceutico, robotin_gerente, robotin_auth;
GRANT USAGE ON SCHEMA farmacia
  TO robotin_cliente, robotin_farmaceutico, robotin_gerente, robotin_auth;

GRANT SELECT ON v_catalogo_publico TO robotin_cliente;
GRANT SELECT ON v_catalogo_publico, v_catalogo, v_inventario, sucursal,
  enfermedad, producto_enfermedad TO robotin_farmaceutico;
GRANT SELECT ON ALL TABLES IN SCHEMA farmacia TO robotin_gerente;
REVOKE SELECT ON usuario_app FROM robotin_gerente;
GRANT SELECT (usuario_id, usuario, rol, cliente_id, sucursal_id) ON usuario_app TO robotin_gerente;
GRANT SELECT ON usuario_app TO robotin_auth;

SELECT format('ALTER ROLE %I SET search_path = farmacia, public', r),
       format('ALTER ROLE %I SET default_transaction_read_only = on', r)
FROM unnest(ARRAY['robotin_cliente','robotin_farmaceutico','robotin_gerente','robotin_auth']) r \gexec
