FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app:/app/proto

COPY proto ./proto
COPY gateway/requirements.txt ./gateway/requirements.txt

RUN pip install --no-cache-dir -r gateway/requirements.txt

COPY services ./services
COPY gateway ./gateway

WORKDIR /app/gateway

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
