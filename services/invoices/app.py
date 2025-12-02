import asyncio
import os
from typing import Dict, List

import grpc
from fastapi import FastAPI, HTTPException

from proto import invoices_pb2, invoices_pb2_grpc

HTTP_PORT = int(os.getenv("PORT", "8003"))
GRPC_PORT = int(os.getenv("GRPC_PORT", "50053"))

# Simple in-memory data for demo purposes
PRODUCT_PRICING: Dict[str, float] = {"p1": 39.99, "p2": 119.0, "p3": 329.5}
INVOICES: List[dict] = [
    {
        "id": "i1",
        "customer_id": "c1",
        "items": [
            {"product_id": "p2", "quantity": 1},
            {"product_id": "p1", "quantity": 2},
        ],
    },
    {
        "id": "i2",
        "customer_id": "c2",
        "items": [
            {"product_id": "p3", "quantity": 1},
        ],
    },
    {
        "id": "i3",
        "customer_id": "c3",
        "items": [
            {"product_id": "p1", "quantity": 3},
            {"product_id": "p2", "quantity": 1},
        ],
    },
]


def compute_total(invoice: dict) -> float:
    total = 0.0
    for item in invoice.get("items", []):
        price = PRODUCT_PRICING.get(item["product_id"], 0)
        total += price * item["quantity"]
    return round(total, 2)


class InvoicesService(invoices_pb2_grpc.InvoicesServicer):
    async def ListInvoices(self, request, context):
        items = []
        for invoice in INVOICES:
            total = compute_total(invoice)
            pb_items = [
                invoices_pb2.InvoiceItem(**item) for item in invoice.get("items", [])
            ]
            items.append(
                invoices_pb2.Invoice(
                    id=invoice["id"],
                    customer_id=invoice["customer_id"],
                    items=pb_items,
                    total=total,
                )
            )
        return invoices_pb2.InvoiceList(items=items)

    async def GetInvoice(self, request, context):
        invoice = next((i for i in INVOICES if i["id"] == request.id), None)
        if not invoice:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Invoice not found")
            return invoices_pb2.Invoice()
        total = compute_total(invoice)
        pb_items = [
            invoices_pb2.InvoiceItem(**item) for item in invoice.get("items", [])
        ]
        return invoices_pb2.Invoice(
            id=invoice["id"],
            customer_id=invoice["customer_id"],
            items=pb_items,
            total=total,
        )


app = FastAPI(title="Invoices Service", version="0.1.0")
grpc_server = grpc.aio.server()
invoices_pb2_grpc.add_InvoicesServicer_to_server(InvoicesService(), grpc_server)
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


@app.get("/invoices")
async def list_invoices():
    payload = []
    for invoice in INVOICES:
        payload.append({**invoice, "total": compute_total(invoice)})
    return payload


@app.get("/invoices/{invoice_id}")
async def get_invoice(invoice_id: str):
    invoice = next((i for i in INVOICES if i["id"] == invoice_id), None)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {**invoice, "total": compute_total(invoice)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=HTTP_PORT,
    )
