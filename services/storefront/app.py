import asyncio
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


async def forward(client: httpx.AsyncClient, method: str, url: str, body: bytes | None = None) -> Response:
    for _ in range(ATTEMPTS):
        try:
            r = await client.request(
                method, url, content=body,
                headers={"Content-Type": "application/json"},
            )
        except httpx.HTTPError:
            continue
        if r.status_code < 500:
            break
    else:
        return Response('{"detail":"upstream failed"}', 502, media_type="application/json")
    return Response(r.content, r.status_code, media_type="application/json")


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
    async with app.state.checkout_slots:
        return await forward(
            app.state.checkout, "POST", f"{CHECKOUT_URL}/orders", await request.body()
        )
