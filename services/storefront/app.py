import asyncio
import random
import uuid
from contextlib import asynccontextmanager

import httpx
from metrics import instrument
from fastapi import FastAPI, Request, Response

CATALOG_URL = "http://catalog:8000"
CHECKOUT_URL = "http://checkout:8000"
ATTEMPTS = 3
MAX_CHECKOUTS = 30


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Separate pools: slow checkouts cannot use up browse connections
    app.state.catalog = httpx.AsyncClient(
        timeout=1.0, limits=httpx.Limits(max_connections=50)
    )
    app.state.checkout = httpx.AsyncClient(
        timeout=3.0, limits=httpx.Limits(max_connections=MAX_CHECKOUTS)
    )
    app.state.checkout_slots = asyncio.Semaphore(MAX_CHECKOUTS)
    yield
    await app.state.catalog.aclose()
    await app.state.checkout.aclose()


app = FastAPI(title="storefront", lifespan=lifespan)
instrument(app)


# Retry budget: retries may add only about 10% extra load
tokens = 10.0


async def forward(client: httpx.AsyncClient, method: str, url: str,
                  body: bytes | None = None, headers: dict | None = None) -> Response:
    global tokens
    tokens = min(10.0, tokens + 0.1)
    result = Response('{"detail":"upstream failed"}', 502, media_type="application/json")
    for attempt in range(ATTEMPTS):
        try:
            r = await client.request(
                method, url, content=body,
                headers={"Content-Type": "application/json", **(headers or {})},
            )
            result = Response(r.content, r.status_code, media_type="application/json")
            if r.status_code != 502 or method != "GET":
                return result
        except (httpx.ConnectError, httpx.ConnectTimeout):
            pass  # never reached the service, safe to retry
        except httpx.TimeoutException:
            return Response('{"detail":"upstream timeout"}', 504, media_type="application/json")
        except httpx.HTTPError:
            if method != "GET":
                return result
        if attempt == ATTEMPTS - 1 or tokens < 1:
            break
        tokens -= 1
        await asyncio.sleep(random.uniform(0, 0.1 * 2**attempt))
    return result


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products/{product_id}")
async def product(product_id: int):
    return await forward(app.state.catalog, "GET", f"{CATALOG_URL}/products/{product_id}")


@app.post("/orders")
async def order(request: Request):
    if app.state.checkout_slots.locked():
        return Response('{"detail":"checkout busy"}', 503, media_type="application/json")
    key = request.headers.get("Idempotency-Key") or str(uuid.uuid4())
    async with app.state.checkout_slots:
        return await forward(
            app.state.checkout, "POST", f"{CHECKOUT_URL}/orders", await request.body(),
            {"Idempotency-Key": key},
        )
