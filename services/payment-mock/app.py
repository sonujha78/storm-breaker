import uuid

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="payment-mock")


class Charge(BaseModel):
    order_id: str
    amount: float


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/charge")
def charge(c: Charge):
    return {"payment_id": str(uuid.uuid4()), "order_id": c.order_id, "status": "approved"}
