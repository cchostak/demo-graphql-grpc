FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app:/app/proto

COPY proto ./proto
COPY services/invoices/requirements.txt ./services/invoices/requirements.txt

RUN pip install --no-cache-dir -r services/invoices/requirements.txt

COPY services ./services

WORKDIR /app/services/invoices

EXPOSE 8003 50053

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8003"]
