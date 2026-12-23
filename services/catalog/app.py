import json
import os
from contextlib import asynccontextmanager

import asyncpg
import redis.asyncio as redis
from metrics import instrument
from fastapi import FastAPI, HTTPException

CACHE_TTL = int(os.getenv("CACHE_TTL", "30"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await asyncpg.create_pool(
        host="pgbouncer", port=6432, user="shop", database="shop",
        password=os.environ["POSTGRES_PASSWORD"], min_size=2, max_size=10,
    )
    app.state.cache = redis.Redis(host="redis", decode_responses=True)
    yield
    await app.state.cache.aclose()
    await app.state.db.close()


app = FastAPI(title="catalog", lifespan=lifespan)
instrument(app)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products/{product_id}")
async def product(product_id: int):
    key = f"product:{product_id}"
    cached = await app.state.cache.get(key)
    if cached:
        return {**json.loads(cached), "source": "cache"}

    row = await app.state.db.fetchrow(
        "SELECT id, name, price FROM products WHERE id = $1", product_id
    )
    if row is None:
        raise HTTPException(status_code=404, detail="product not found")

    data = {"id": row["id"], "name": row["name"], "price": float(row["price"])}
    await app.state.cache.set(key, json.dumps(data), ex=CACHE_TTL)
    return {**data, "source": "db"}
