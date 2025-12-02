import asyncio
import os
from typing import List

import grpc
from fastapi import FastAPI, HTTPException

from proto import customers_pb2, customers_pb2_grpc

CUSTOMERS: List[dict] = [
    {
        "id": "c1",
        "name": "Avery Carter",
        "email": "avery.carter@example.com",
    },
    {
        "id": "c2",
        "name": "Riley Chen",
        "email": "riley.chen@example.com",
    },
    {
        "id": "c3",
        "name": "Samira Patel",
        "email": "samira.patel@example.com",
    },
]

HTTP_PORT = int(os.getenv("PORT", "8002"))
GRPC_PORT = int(os.getenv("GRPC_PORT", "50052"))


class CustomersService(customers_pb2_grpc.CustomersServicer):
    async def ListCustomers(self, request, context):
        items = [customers_pb2.Customer(**customer) for customer in CUSTOMERS]
        return customers_pb2.CustomerList(items=items)

    async def GetCustomer(self, request, context):
        customer = next((c for c in CUSTOMERS if c["id"] == request.id), None)
        if not customer:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Customer not found")
            return customers_pb2.Customer()
        return customers_pb2.Customer(**customer)


app = FastAPI(title="Customers Service", version="0.1.0")
grpc_server = grpc.aio.server()
customers_pb2_grpc.add_CustomersServicer_to_server(CustomersService(), grpc_server)
grpc_server.add_insecure_port(f"[::]:{GRPC_PORT}")


async def serve_grpc():
    await grpc_server.start()
    await grpc_server.wait_for_termination()


@app.on_event("startup")
async def startup_event():
    app.state.grpc_task = asyncio.create_task(serve_grpc())


@app.on_event("shutdown")
async def shutdown_event():
    await grpc_server.stop(grace=None)
    task = getattr(app.state, "grpc_task", None)
    if task:
        await task


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/customers")
async def list_customers():
    return CUSTOMERS


@app.get("/customers/{customer_id}")
async def get_customer(customer_id: str):
    customer = next((c for c in CUSTOMERS if c["id"] == customer_id), None)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=HTTP_PORT,
    )
