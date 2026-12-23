import asyncio
import os
import uuid
from contextlib import asynccontextmanager

import asyncpg
import httpx
from breaker import CircuitBreaker
from metrics import instrument
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

PAYMENT_URL = os.getenv("PAYMENT_URL", "http://payment-mock:8000")
breaker = CircuitBreaker()


class Order(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=10)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await asyncpg.create_pool(
        host="pgbouncer", port=6432, user="shop", database="shop",
        password=os.environ["POSTGRES_PASSWORD"], min_size=2, max_size=10,
    )
    app.state.http = httpx.AsyncClient(base_url=PAYMENT_URL, timeout=httpx.Timeout(2.0, connect=0.5))
    app.state.slots = asyncio.Semaphore(20)
    yield
    await app.state.http.aclose()
    await app.state.db.close()


app = FastAPI(title="checkout", lifespan=lifespan)
instrument(app)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/orders", status_code=201)
async def create_order(order: Order, idempotency_key: str | None = Header(default=None)):
    # Bulkhead: reject quickly instead of piling up behind a slow provider
    if breaker.rejecting():
        raise HTTPException(status_code=503, detail="payments unavailable, please try later")
    if app.state.slots.locked():
        raise HTTPException(status_code=503, detail="checkout busy")
    async with app.state.slots:
        return await process(order, idempotency_key)


async def set_status(order_id: uuid.UUID, status: str):
    await app.state.db.execute("UPDATE orders SET status = $2 WHERE id = $1", order_id, status)


async def process(order: Order, key: str | None):
    # Same key gives the same order id, so a repeat cannot create a second order
    order_id = uuid.uuid5(uuid.NAMESPACE_URL, key) if key else uuid.uuid4()
    async with app.state.db.acquire() as conn:
        price = await conn.fetchval("SELECT price FROM products WHERE id = $1", order.product_id)
        if price is None:
            raise HTTPException(status_code=404, detail="product not found")
        created = await conn.fetchval(
            "INSERT INTO orders (id, product_id, quantity, status) VALUES ($1, $2, $3, 'pending') ON CONFLICT (id) DO NOTHING RETURNING id",
            order_id, order.product_id, order.quantity,
        )

    if created is None:
        status = await app.state.db.fetchval("SELECT status FROM orders WHERE id = $1", order_id)
        if status == "paid":
            return {"order_id": str(order_id), "status": status}
        raise HTTPException(status_code=409, detail=f"order already {status}")

    # No database connection is held while waiting for the provider
    if not breaker.allow():
        await set_status(order_id, "payment_failed")
        raise HTTPException(status_code=503, detail="payments unavailable, please try later")
    ok = False
    try:
        r = await app.state.http.post(
            "/charge",
            json={"order_id": str(order_id), "amount": float(price) * order.quantity},
        )
        r.raise_for_status()
        ok = True
    except httpx.TimeoutException:
        # The charge may still have happened, so do not call it failed
        await set_status(order_id, "payment_unknown")
        raise HTTPException(status_code=504, detail="payment timed out")
    except httpx.HTTPError:
        await set_status(order_id, "payment_failed")
        raise HTTPException(status_code=502, detail="payment failed")
    finally:
        breaker.success() if ok else breaker.failure()

    await set_status(order_id, "paid")
    return {"order_id": str(order_id), "status": "paid"}
