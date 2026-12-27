FROM python:3.12-slim
WORKDIR /app
COPY robotin/requirements.txt robotin/requirements.txt
RUN pip install --no-cache-dir -r robotin/requirements.txt
COPY robotin robotin
ENV PYTHONUNBUFFERED=1
EXPOSE 8501
CMD ["streamlit", "run", "robotin/app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
