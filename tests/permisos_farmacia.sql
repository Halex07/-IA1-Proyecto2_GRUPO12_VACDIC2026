\set ON_ERROR_STOP on
CREATE FUNCTION pg_temp.negado(q text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  BEGIN EXECUTE q;
  EXCEPTION WHEN insufficient_privilege THEN RETURN;
  END;
  RAISE EXCEPTION 'FUGA: % pudo ejecutar %', current_user, q;
END $$;
SET search_path = farmacia, public;

SET ROLE robotin_cliente;
SELECT * FROM v_catalogo_publico LIMIT 1;
SELECT pg_temp.negado('SELECT * FROM venta');
SELECT pg_temp.negado('SELECT * FROM cliente');
SELECT pg_temp.negado('SELECT * FROM producto');
SELECT pg_temp.negado('SELECT * FROM v_inventario');
SELECT pg_temp.negado('SELECT * FROM usuario_app');

SET ROLE robotin_farmaceutico;
SELECT * FROM v_inventario LIMIT 1;
SELECT pg_temp.negado('SELECT * FROM venta');
SELECT pg_temp.negado('SELECT * FROM detalle_venta');
SELECT pg_temp.negado('SELECT * FROM cliente');

SET ROLE robotin_gerente;
SELECT count(*) FROM venta;
SELECT pg_temp.negado('DELETE FROM venta');
SELECT pg_temp.negado('SELECT hash_contrasena FROM usuario_app');
