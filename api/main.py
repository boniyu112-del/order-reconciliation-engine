from fastapi import FastAPI
from pydantic import BaseModel

from src.reconciliation import reconcile_orders


app = FastAPI(
    title="Order Reconciliation API",
    version="1.1.0",
)


class ReconcileRequest(BaseModel):
    orders_a: list[object]
    orders_b: list[object]


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/reconcile")
def reconcile(request: ReconcileRequest):
    return reconcile_orders(
        request.orders_a,
        request.orders_b,
    )
