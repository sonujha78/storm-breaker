import asyncio
import json
import os
import random
import time
from contextlib import asynccontextmanager

import asyncpg
import redis.asyncio as redis
from metrics import instrument
from prometheus_client import Counter
from fastapi import FastAPI, HTTPException

CACHE_TTL = int(os.getenv("CACHE_TTL", "30"))
STALE_TTL = 60
INFLIGHT: dict[str, asyncio.Task] = {}
DB_READS = Counter("catalog_db_reads_total", "Product reads that reached the database")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await asyncpg.create_pool(
        host=os.getenv("DB_HOST", "pgbouncer"), port=int(os.getenv("DB_PORT", "6432")), user="shop", database="shop",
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


async def load(product_id: int, key: str):
    DB_READS.inc()
    row = await app.state.db.fetchrow(
        "SELECT id, name, price FROM products WHERE id = $1", product_id
    )
    if row is None:
        return None
    data = {"id": row["id"], "name": row["name"], "price": float(row["price"])}
    # Jitter stops many keys from expiring at the same moment
    entry = {"data": data, "fresh_until": time.time() + CACHE_TTL * random.uniform(0.8, 1.2)}
    await app.state.cache.set(key, json.dumps(entry), ex=CACHE_TTL + STALE_TTL)
    return data


def refresh(product_id: int, key: str) -> asyncio.Task:
    # Single flight: everyone asking for this key shares one database read
    task = INFLIGHT.get(key)
    if task is None:
        task = INFLIGHT[key] = asyncio.create_task(load(product_id, key))
        task.add_done_callback(
            lambda t: (INFLIGHT.pop(key, None), t.cancelled() or t.exception())
        )
    return task


@app.get("/products/{product_id}")
async def product(product_id: int):
    key = f"product:v2:{product_id}"
    cached = await app.state.cache.get(key)
    if cached:
        entry = json.loads(cached)
        if time.time() < entry["fresh_until"]:
            return {**entry["data"], "source": "cache"}
        refresh(product_id, key)  # serve stale now, refresh in the background
        return {**entry["data"], "source": "stale"}

    data = await asyncio.shield(refresh(product_id, key))
    if data is None:
        raise HTTPException(status_code=404, detail="product not found")
    return {**data, "source": "db"}
