FROM python:3.11-slim

WORKDIR /app

# Dockerfile — define a imagem Python 3.11 slim e o comando de inicialização do Uvicorn:
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
