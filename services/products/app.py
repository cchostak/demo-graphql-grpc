import asyncio
import logging
import os
from typing import List, Optional

import grpc
import anyio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from opensearchpy import NotFoundError, OpenSearch
from opensearchpy.helpers import bulk

from proto import products_pb2, products_pb2_grpc

# Seed catalog for bootstrapping the OpenSearch index
SEED_PRODUCTS: List[dict] = [
    {
        "id": "p1",
        "name": "Wireless Mouse",
        "description": "Ergonomic mouse with silent clicks and long battery life",
        "price": 39.99,
    },
    {
        "id": "p2",
        "name": "Mechanical Keyboard",
        "description": "Compact 75% keyboard with hot-swappable switches",
        "price": 119.0,
    },
    {
        "id": "p3",
        "name": "4K Monitor",
        "description": "27-inch IPS panel with crisp colors and thin bezels",
        "price": 329.5,
    },
]

HTTP_PORT = int(os.getenv("PORT", "8001"))
GRPC_PORT = int(os.getenv("GRPC_PORT", "50051"))
OPENSEARCH_HOST = os.getenv("OPENSEARCH_HOST", "http://opensearch:9200")
OPENSEARCH_USERNAME = os.getenv("OPENSEARCH_USERNAME")
OPENSEARCH_PASSWORD = os.getenv("OPENSEARCH_PASSWORD")
PRODUCT_INDEX = os.getenv("PRODUCT_INDEX", "products")

logger = logging.getLogger("products")


class ProductCreate(BaseModel):
    id: str
    name: str
    description: str
    price: float


class ProductStore:
    def __init__(self):
        auth = (
            (OPENSEARCH_USERNAME, OPENSEARCH_PASSWORD)
            if OPENSEARCH_USERNAME and OPENSEARCH_PASSWORD
            else None
        )
        self.client = OpenSearch(
            hosts=[OPENSEARCH_HOST],
            http_auth=auth,
            verify_certs=False,
            ssl_show_warn=False,
        )

    async def wait_until_ready(self, attempts: int = 30, delay: float = 2.0) -> None:
        for attempt in range(1, attempts + 1):
            try:
                await anyio.to_thread.run_sync(
                    lambda: self.client.ping()
                )
                logger.info("Connected to OpenSearch (attempt %s)", attempt)
                return
            except Exception as exc:
                logger.warning(
                    "OpenSearch not ready (attempt %s/%s): %s", attempt, attempts, exc
                )
                if attempt == attempts:
                    raise
                await asyncio.sleep(delay)

    async def ensure_index(self) -> None:
        def _ensure():
            if not self.client.indices.exists(index=PRODUCT_INDEX):
                self.client.indices.create(
                    index=PRODUCT_INDEX,
                    body={
                        "settings": {"number_of_shards": 1, "number_of_replicas": 0},
                        "mappings": {
                            "properties": {
                                "name": {"type": "text"},
                                "description": {"type": "text"},
                                "price": {"type": "double"},
                            }
                        },
                    },
                )

        await anyio.to_thread.run_sync(_ensure)

    async def seed_if_empty(self, products: List[dict]) -> None:
        def _seed():
            count = self.client.count(index=PRODUCT_INDEX)["count"]
            if count > 0:
                return
            actions = [
                {"_index": PRODUCT_INDEX, "_id": product["id"], "_source": product}
                for product in products
            ]
            bulk(self.client, actions)

        await anyio.to_thread.run_sync(_seed)

    async def list_products(self) -> List[dict]:
        def _list():
            result = self.client.search(
                index=PRODUCT_INDEX,
                body={"query": {"match_all": {}}, "size": 500},
            )
            return [hit["_source"] | {"id": hit["_id"]} for hit in result["hits"]["hits"]]

        return await anyio.to_thread.run_sync(_list)

    async def get_product(self, product_id: str) -> Optional[dict]:
        def _get():
            try:
                doc = self.client.get(index=PRODUCT_INDEX, id=product_id)
                return doc["_source"] | {"id": doc["_id"]}
            except NotFoundError:
                return None

        return await anyio.to_thread.run_sync(_get)

    async def upsert_product(self, product: dict) -> dict:
        def _upsert():
            self.client.index(index=PRODUCT_INDEX, id=product["id"], body=product)
            return product

        return await anyio.to_thread.run_sync(_upsert)

    async def delete_product(self, product_id: str) -> bool:
        def _delete():
            try:
                self.client.delete(index=PRODUCT_INDEX, id=product_id)
                return True
            except NotFoundError:
                return False

        return await anyio.to_thread.run_sync(_delete)


store = ProductStore()


class ProductsService(products_pb2_grpc.ProductsServicer):
    async def ListProducts(self, request, context):
        products = await store.list_products()
        items = [products_pb2.Product(**product) for product in products]
        return products_pb2.ProductList(items=items)

    async def GetProduct(self, request, context):
        product = await store.get_product(request.id)
        if not product:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Product not found")
            return products_pb2.Product()
        return products_pb2.Product(**product)


app = FastAPI(title="Products Service", version="0.2.0")
grpc_server = grpc.aio.server()
products_pb2_grpc.add_ProductsServicer_to_server(ProductsService(), grpc_server)
grpc_server.add_insecure_port(f"[::]:{GRPC_PORT}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def serve_grpc():
    await grpc_server.start()
    await grpc_server.wait_for_termination()


@app.on_event("startup")
async def startup_event():
    await store.wait_until_ready()
    await store.ensure_index()
    await store.seed_if_empty(SEED_PRODUCTS)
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


@app.get("/products")
async def list_products():
    return await store.list_products()


@app.get("/products/{product_id}")
async def get_product(product_id: str):
    product = await store.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/products", status_code=201)
async def create_product(product: ProductCreate):
    existing = await store.get_product(product.id)
    if existing:
        raise HTTPException(status_code=400, detail="Product with that id already exists")
    await store.upsert_product(product.dict())
    return product


@app.put("/products/{product_id}")
async def update_product(product_id: str, product: ProductCreate):
    if product_id != product.id:
        raise HTTPException(status_code=400, detail="Path id and payload id must match")
    await store.upsert_product(product.dict())
    return product


@app.delete("/products/{product_id}", status_code=204)
async def delete_product(product_id: str):
    deleted = await store.delete_product(product_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Product not found")
    return {}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=HTTP_PORT,
    )
