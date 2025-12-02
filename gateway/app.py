import os
from typing import List, Optional

import grpc
import strawberry
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from proto import (
    customers_pb2,
    customers_pb2_grpc,
    invoices_pb2,
    invoices_pb2_grpc,
    products_pb2,
    products_pb2_grpc,
)

PRODUCTS_GRPC_TARGET = os.getenv("PRODUCTS_GRPC", "products:50051")
CUSTOMERS_GRPC_TARGET = os.getenv("CUSTOMERS_GRPC", "customers:50052")
INVOICES_GRPC_TARGET = os.getenv("INVOICES_GRPC", "invoices:50053")
HTTP_PORT = int(os.getenv("PORT", "8080"))


class ServicesClient:
    def __init__(self):
        self.products_channel: Optional[grpc.aio.Channel] = None
        self.customers_channel: Optional[grpc.aio.Channel] = None
        self.invoices_channel: Optional[grpc.aio.Channel] = None
        self.products_stub: Optional[products_pb2_grpc.ProductsStub] = None
        self.customers_stub: Optional[customers_pb2_grpc.CustomersStub] = None
        self.invoices_stub: Optional[invoices_pb2_grpc.InvoicesStub] = None

    async def connect(self) -> None:
        self.products_channel = grpc.aio.insecure_channel(PRODUCTS_GRPC_TARGET)
        self.customers_channel = grpc.aio.insecure_channel(CUSTOMERS_GRPC_TARGET)
        self.invoices_channel = grpc.aio.insecure_channel(INVOICES_GRPC_TARGET)
        self.products_stub = products_pb2_grpc.ProductsStub(self.products_channel)
        self.customers_stub = customers_pb2_grpc.CustomersStub(self.customers_channel)
        self.invoices_stub = invoices_pb2_grpc.InvoicesStub(self.invoices_channel)

    async def close(self) -> None:
        if self.products_channel:
            await self.products_channel.close()
        if self.customers_channel:
            await self.customers_channel.close()
        if self.invoices_channel:
            await self.invoices_channel.close()

    async def list_products(self) -> List["Product"]:
        response = await self.products_stub.ListProducts(products_pb2.Empty())
        return [pb_to_product(item) for item in response.items]

    async def get_product(self, product_id: str) -> Optional["Product"]:
        try:
            response = await self.products_stub.GetProduct(
                products_pb2.ProductId(id=product_id)
            )
            return pb_to_product(response) if response.id else None
        except grpc.aio.AioRpcError:
            return None

    async def list_customers(self) -> List["Customer"]:
        response = await self.customers_stub.ListCustomers(customers_pb2.Empty())
        return [pb_to_customer(item) for item in response.items]

    async def get_customer(self, customer_id: str) -> Optional["Customer"]:
        try:
            response = await self.customers_stub.GetCustomer(
                customers_pb2.CustomerId(id=customer_id)
            )
            return pb_to_customer(response) if response.id else None
        except grpc.aio.AioRpcError:
            return None

    async def list_invoices(self) -> List["Invoice"]:
        response = await self.invoices_stub.ListInvoices(invoices_pb2.Empty())
        return [pb_to_invoice(item) for item in response.items]

    async def get_invoice(self, invoice_id: str) -> Optional["Invoice"]:
        try:
            response = await self.invoices_stub.GetInvoice(
                invoices_pb2.InvoiceId(id=invoice_id)
            )
            return pb_to_invoice(response) if response.id else None
        except grpc.aio.AioRpcError:
            return None


@strawberry.type
class Product:
    id: str
    name: str
    description: str
    price: float


@strawberry.type
class Customer:
    id: str
    name: str
    email: str


@strawberry.type
class InvoiceItem:
    product_id: str
    quantity: int

    @strawberry.field
    async def product(self, info) -> Optional[Product]:
        services: ServicesClient = info.context["services"]
        return await services.get_product(self.product_id)


@strawberry.type
class Invoice:
    id: str
    customer_id: str
    total: float
    items: List[InvoiceItem]

    @strawberry.field
    async def customer(self, info) -> Optional[Customer]:
        services: ServicesClient = info.context["services"]
        return await services.get_customer(self.customer_id)


def pb_to_product(message: products_pb2.Product) -> Product:
    return Product(
        id=message.id,
        name=message.name,
        description=message.description,
        price=message.price,
    )


def pb_to_customer(message: customers_pb2.Customer) -> Customer:
    return Customer(id=message.id, name=message.name, email=message.email)


def pb_to_invoice(message: invoices_pb2.Invoice) -> Invoice:
    items = [
        InvoiceItem(product_id=item.product_id, quantity=item.quantity)
        for item in message.items
    ]
    return Invoice(
        id=message.id,
        customer_id=message.customer_id,
        items=items,
        total=message.total,
    )


services_client = ServicesClient()


async def get_context():
    return {"services": services_client}


@strawberry.type
class Query:
    @strawberry.field
    async def products(self, info) -> List[Product]:
        return await info.context["services"].list_products()

    @strawberry.field
    async def product(self, info, id: str) -> Optional[Product]:
        return await info.context["services"].get_product(id)

    @strawberry.field
    async def customers(self, info) -> List[Customer]:
        return await info.context["services"].list_customers()

    @strawberry.field
    async def customer(self, info, id: str) -> Optional[Customer]:
        return await info.context["services"].get_customer(id)

    @strawberry.field
    async def invoices(self, info) -> List[Invoice]:
        return await info.context["services"].list_invoices()

    @strawberry.field
    async def invoice(self, info, id: str) -> Optional[Invoice]:
        return await info.context["services"].get_invoice(id)


schema = strawberry.Schema(Query)
graphql_app = GraphQLRouter(schema, context_getter=get_context)

app = FastAPI(title="GraphQL Gateway", version="0.1.0")
app.include_router(graphql_app, prefix="/graphql")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.on_event("startup")
async def startup_event():
    await services_client.connect()


@app.on_event("shutdown")
async def shutdown_event():
    await services_client.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=HTTP_PORT,
    )
