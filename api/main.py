import os
import hmac

from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from psycopg import OperationalError

from src.reconciliation import reconcile_orders
from src.reconciliation_store import (
    save_reconciliation_run,
    get_reconciliation_run,
)


app = FastAPI(
    title="Order Reconciliation API",
    version="1.1.0",
)


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


def require_api_key(
    supplied_key: str | None = Depends(api_key_header),
):
    expected_key = os.environ.get("RECONCILIATION_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured",
        )

    if not supplied_key or not hmac.compare_digest(
        supplied_key,
        expected_key,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
        )



class ReconcileRequest(BaseModel):
    orders_a: list[object]
    orders_b: list[object]


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/reconcile", dependencies=[Depends(require_api_key)])
def reconcile(request: ReconcileRequest):
    return reconcile_orders(
        request.orders_a,
        request.orders_b,
    )


@app.post("/reconcile/save", dependencies=[Depends(require_api_key)])
def reconcile_and_save(request: ReconcileRequest):
    request_data = request.model_dump()

    result = reconcile_orders(
        request.orders_a,
        request.orders_b,
    )

    try:
        record_id = save_reconciliation_run(
            request_data,
            result,
        )
    except OperationalError:
        raise HTTPException(
            status_code=503,
            detail="Database temporarily unavailable",
        ) from None

    return {
        "id": record_id,
        "result": result,
    }


@app.get("/reconcile/history/{record_id}", dependencies=[Depends(require_api_key)])
def reconciliation_history(record_id: int):
    if record_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Record ID must be positive",
        )

    try:
        record = get_reconciliation_run(record_id)
    except OperationalError:
        raise HTTPException(
            status_code=503,
            detail="Database temporarily unavailable",
        ) from None

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Reconciliation record not found",
        )

    return record
