# Desde la raíz del repositorio:  docker build -f servers/citas/Dockerfile -t robotin-citas .
# Las credenciales de Google NO van en la imagen: se montan como volumen (-v ./secretos:/secretos:ro).
FROM python:3.12-slim
WORKDIR /app
COPY servers/citas/requirements.txt servers/citas/requirements.txt
RUN pip install --no-cache-dir -r servers/citas/requirements.txt
COPY servers/citas servers/citas
ENV PYTHONUNBUFFERED=1
EXPOSE 8005
CMD ["python", "-m", "servers.citas.servidor"]
