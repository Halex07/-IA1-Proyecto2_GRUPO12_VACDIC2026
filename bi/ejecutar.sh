#!/bin/sh
# Un solo comando contra cualquier base: DB_URL=postgresql+psycopg2://usuario:clave@host:5433/farmacia sh bi/ejecutar.sh
papermill bi/analisis.ipynb bi/salida/analisis_ejecutado.ipynb -p modelo "${MODELO:-auto}" -p salida "${SALIDA:-bi/salida}"
