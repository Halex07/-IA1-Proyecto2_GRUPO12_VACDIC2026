INSERT INTO servicio VALUES (1,'Vacunacion',30);
SET ROLE robotin_citas;
BEGIN;
SELECT set_config('app.rol','cliente',true), set_config('app.cliente_id','1',true);
INSERT INTO cita(cliente_id,servicio_id,sucursal_id,inicio,fin)
VALUES (1,1,1,'2030-01-07 09:00-06','2030-01-07 09:30-06');
COMMIT;
BEGIN;
SELECT set_config('app.rol','cliente',true), set_config('app.cliente_id','2',true);
DO $$ DECLARE n int; BEGIN
  ASSERT (SELECT count(*) FROM cita) = 0, 've citas ajenas';
  UPDATE cita SET estado='cancelada'; GET DIAGNOSTICS n = ROW_COUNT;
  ASSERT n = 0, 'cancela citas ajenas';
  BEGIN
    INSERT INTO cita(cliente_id,servicio_id,sucursal_id,inicio,fin)
    VALUES (2,1,1,'2030-01-07 09:15-06','2030-01-07 09:45-06');
    RAISE EXCEPTION 'doble reserva';
  EXCEPTION WHEN exclusion_violation THEN NULL;
  END;
END $$;
ROLLBACK;
