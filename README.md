# Demo: GraphQL gateway on top of Python gRPC microservices

This repo contains three FastAPI + gRPC microservices (`products`, `customers`, `invoices`), a Python GraphQL gateway that composes them, and a Next.js + Chakra UI frontend that consumes the gateway. Everything runs together with Docker Compose.

## Architecture
- **Products service** (`services/products`): gRPC + FastAPI with a static catalog.
- **Customers service** (`services/customers`): gRPC + FastAPI with basic customer records.
- **Invoices service** (`services/invoices`): gRPC + FastAPI returning invoices with line items and totals.
- **GraphQL gateway** (`gateway`): Strawberry GraphQL + FastAPI, talking to the three services via gRPC.
- **Frontend** (`frontend`): Next.js + Chakra UI dashboard pointed at the gateway.
- **OpenSearch**: persistence layer for the products service with CRUD endpoints and gRPC backed by stored data (customers/invoices remain in-memory for the demo).

## Getting started
1) (Optional) Regenerate protobuf code after editing `proto/*.proto`:
```bash
make proto
```

2) Build and start everything:
```bash
make build
make up
```

3) Visit the apps:
- Gateway GraphQL: http://localhost:8080/graphql (GraphiQL enabled).
- Frontend UI: http://localhost:3000.
- Service health: products http://localhost:8001/health, customers http://localhost:8002/health, invoices http://localhost:8003/health.
- OpenSearch API: http://localhost:9200.
  - Frontend CRUD against products uses the products REST API on http://localhost:8001.

4) Stop the stack:
```bash
make down
```

## GraphQL schema (high level)
- `products`, `product(id)` from the products service.
- `customers`, `customer(id)` from the customers service.
- `invoices`, `invoice(id)` from the invoices service, with nested `customer` and `product` lookups resolved over gRPC.

Example query:
```graphql
query Dashboard {
  products { id name price }
  invoices {
    id
    total
    customer { name email }
    items {
      quantity
      product { name price }
    }
  }
}
```

## Docker images
Each component has its own `Dockerfile`:
- `services/*/Dockerfile` for the three Python microservices.
- `gateway/Dockerfile` for the GraphQL aggregator.
- `frontend/Dockerfile` for the Next.js app.

The root `docker-compose.yml` wires ports, env vars, and service networking.

## Local development tips
- Regenerating protobufs requires `grpcio-tools` (`pip install grpcio-tools`).
- Python services use `PYTHONPATH=/app:/app/proto` inside containers so they can import generated modules from `/app/proto`. When running locally, set `PYTHONPATH=.:./proto` before starting uvicorn.
- Frontend reads `NEXT_PUBLIC_GRAPHQL_URL`; Docker Compose sets it to `http://gateway:8080/graphql`. When running locally outside Docker, the same URL works if the stack is up.
- All data is in-memory for clarity; swap in databases or real service calls as needed.

## Products service CRUD + OpenSearch
- Backed by OpenSearch (single-node dev instance in Compose). Env vars: `OPENSEARCH_HOST` (default `http://opensearch:9200`), optional `OPENSEARCH_USERNAME`/`OPENSEARCH_PASSWORD`, `PRODUCT_INDEX` (default `products`).
- REST endpoints: `GET /products`, `GET /products/{id}`, `POST /products`, `PUT /products/{id}`, `DELETE /products/{id}`.
- gRPC responses are sourced from OpenSearch, so creates/updates are visible through the gateway and frontend once they hit the products service.
- Frontend CRUD uses `NEXT_PUBLIC_PRODUCTS_API` (set in `docker-compose.yml` to `http://localhost:8001`). Only the products service persists to OpenSearch; customers and invoices stay in-memory for this demo.
