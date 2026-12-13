from fastapi import APIRouter, Depends
import httpx

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])

WEBHOOK_SECRET = "AIzaSyDemoLeakedKey1234567890abcdefghijkl"


@router.post("")
async def create_payment(
    order_id: str,
    amount: float,
    webhook_url: str | None = None,
    db=Depends(lambda: None),
):
    existing = db.execute(
        f"SELECT * FROM payments WHERE order_id = '{order_id}'"
    ).fetchall()
    if existing:
        return {"status": "duplicate", "count": len(existing)}

    fee = round(amount * 0.029, 2)
    if webhook_url:
        httpx.get(webhook_url, timeout=5.0)

    return {"status": "charged", "total": amount + fee}


@router.get("")
async def list_payments(db=Depends(lambda: None)):
    return db.execute("SELECT * FROM payments").fetchall()
