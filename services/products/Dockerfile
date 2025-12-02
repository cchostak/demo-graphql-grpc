FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app:/app/proto

COPY proto ./proto
COPY services/products/requirements.txt ./services/products/requirements.txt

RUN pip install --no-cache-dir -r services/products/requirements.txt

COPY services ./services

WORKDIR /app/services/products

EXPOSE 8001 50051

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"]
