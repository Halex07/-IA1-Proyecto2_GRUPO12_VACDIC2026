-- Asigna la contraseña de robotin_citas desde la variable de entorno CITAS_PASSWORD.
\getenv clave CITAS_PASSWORD
ALTER ROLE robotin_citas PASSWORD :'clave';
