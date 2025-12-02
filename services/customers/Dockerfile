FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app:/app/proto

COPY proto ./proto
COPY services/customers/requirements.txt ./services/customers/requirements.txt

RUN pip install --no-cache-dir -r services/customers/requirements.txt

COPY services ./services

WORKDIR /app/services/customers

EXPOSE 8002 50052

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8002"]
