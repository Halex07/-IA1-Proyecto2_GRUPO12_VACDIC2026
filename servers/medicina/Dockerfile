# Se construye desde la raíz del repositorio:
#   docker build -f servers/medicina/Dockerfile -t robotin-medicina .
FROM swipl:9.2.9
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN python3 -m venv /venv
ENV PATH="/venv/bin:$PATH" PYTHONUNBUFFERED=1 PROLOG_BACKEND=subprocess
COPY servers/medicina/requirements.txt servers/medicina/requirements.txt
RUN pip install --no-cache-dir -r servers/medicina/requirements.txt
COPY servers/medicina servers/medicina
EXPOSE 8001
ENTRYPOINT ["python3", "-m", "servers.medicina.servidor"]
