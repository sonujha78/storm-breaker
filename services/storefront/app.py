from contextlib import asynccontextmanager

import httpx
from metrics import instrument
from fastapi import FastAPI, Request, Response

CATALOG_URL = "http://catalog:8000"
CHECKOUT_URL = "http://checkout:8000"
ATTEMPTS = 3


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http = httpx.AsyncClient(
        timeout=30.0, limits=httpx.Limits(max_connections=20)
    )
    yield
    await app.state.http.aclose()


app = FastAPI(title="storefront", lifespan=lifespan)
instrument(app)


async def forward(method: str, url: str, body: bytes | None = None) -> Response:
    for _ in range(ATTEMPTS):
        try:
            r = await app.state.http.request(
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
    return await forward("GET", f"{CATALOG_URL}/products/{product_id}")


@app.post("/orders")
async def order(request: Request):
    return await forward("POST", f"{CHECKOUT_URL}/orders", await request.body())
