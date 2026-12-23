import os
import uuid
from contextlib import asynccontextmanager

import asyncpg
import httpx
from metrics import instrument
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

PAYMENT_URL = os.getenv("PAYMENT_URL", "http://payment-mock:8000")


class Order(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=10)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await asyncpg.create_pool(
        host="pgbouncer", port=6432, user="shop", database="shop",
        password=os.environ["POSTGRES_PASSWORD"], min_size=2, max_size=10,
    )
    app.state.http = httpx.AsyncClient(base_url=PAYMENT_URL, timeout=30.0)
    yield
    await app.state.http.aclose()
    await app.state.db.close()


app = FastAPI(title="checkout", lifespan=lifespan)
instrument(app)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/orders", status_code=201)
async def create_order(order: Order):
    order_id = uuid.uuid4()
    async with app.state.db.acquire() as conn, conn.transaction():
        price = await conn.fetchval(
            "SELECT price FROM products WHERE id = $1", order.product_id
        )
        if price is None:
            raise HTTPException(status_code=404, detail="product not found")

        await conn.execute(
            "INSERT INTO orders (id, product_id, quantity, status) VALUES ($1, $2, $3, 'pending')",
            order_id, order.product_id, order.quantity,
        )
        try:
            r = await app.state.http.post(
                "/charge",
                json={"order_id": str(order_id), "amount": float(price) * order.quantity},
            )
            r.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(status_code=502, detail="payment failed")

        await conn.execute("UPDATE orders SET status = 'paid' WHERE id = $1", order_id)
    return {"order_id": str(order_id), "status": "paid"}
