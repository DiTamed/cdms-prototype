import asyncio
import random
from contextlib import asynccontextmanager
from threading import Lock

from faker import Faker
from fastapi import FastAPI, HTTPException, Query

fake = Faker()
lock = Lock()
products: dict[int, dict] = {}
failure_enabled = False


def make_product(product_id: int) -> dict:
    return {
        "productId": product_id,
        "sku": f"SKU-{product_id:06d}",
        "partnerSKU": f"PARTNER-{product_id:06d}",
        "productName": fake.catch_phrase(),
        "assetType": "Single",
        "hasSerial": random.choice([True, False]),
        "hasExpiration": random.choice([True, False]),
        "color": fake.color_name(),
        "size": random.choice(["S", "M", "L", "XL"]),
        "description": fake.text(max_nb_chars=100),
        "isActive": True,
        "units": ["PCS"],
        "categories": [],
    }


for product_id in range(1, 101):
    products[product_id] = make_product(product_id)


async def simulate_changes() -> None:
    while True:
        await asyncio.sleep(30)
        with lock:
            if not products:
                return
            product_id = random.choice(list(products))
            products[product_id]["productName"] = fake.catch_phrase()
            products[product_id]["description"] = fake.text(max_nb_chars=100)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(simulate_changes())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title="Simulated VietFul Inventory Service", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "failureEnabled": failure_enabled}


@app.post("/admin/failure/{enabled}")
def set_failure(enabled: bool):
    global failure_enabled
    failure_enabled = enabled
    return {"failureEnabled": failure_enabled}


@app.get("/api/v1/Products")
def list_products(
    PageIndex: int = Query(default=0, ge=0),
    PageSize: int = Query(default=100, ge=1, le=500),
):
    if failure_enabled:
        raise HTTPException(status_code=503, detail="Simulated temporary service failure")
    with lock:
        items = [dict(product) for product in products.values()]
    start = PageIndex * PageSize
    page = items[start:start + PageSize]
    return {"items": page, "pageIndex": PageIndex, "pageSize": PageSize, "total": len(items)}


@app.post("/api/v1/Products")
def create_product(payload: dict):
    if "productId" not in payload:
        raise HTTPException(422, "productId is required")
    product_id = int(payload["productId"])
    with lock:
        if product_id in products:
            raise HTTPException(409, "Product already exists")
        products[product_id] = payload
    return payload


@app.put("/api/v1/Products/{product_id}")
def update_product(product_id: int, payload: dict):
    with lock:
        if product_id not in products:
            raise HTTPException(404, "Product not found")
        payload["productId"] = product_id
        products[product_id] = payload
    return payload
