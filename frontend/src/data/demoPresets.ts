export interface DemoPreset {
  id: string;
  label: string;
  badge: "FAIL" | "PASS" | "WARN";
  description: string;
  projectSlug: string;
  code: string;
}

export const DEMO_PRESETS: DemoPreset[] = [
  {
    id: "buggy-payment",
    label: "Buggy Payment + Secret",
    badge: "FAIL",
    description: "4-step pipeline: catches hardcoded secret, SQLi, float money, missing lock, SSRF & unbounded SELECT.",
    projectSlug: "payment-idempotency-api",
    code: `from fastapi import APIRouter, Depends, HTTPException
import httpx

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])

API_KEY = "demo_secret_token_123456"


@router.post("")
async def create_payment(
    order_id: str,
    amount: float,
    webhook_url: str | None = None,
    db=Depends(get_db),
):
    # 1. Missing idempotency_key check and SELECT FOR UPDATE lock (double-charge race)
    # 2. Using float for monetary amounts and missing amount > 0 validation
    existing = db.execute(
        f"SELECT * FROM payments WHERE order_id = '{order_id}'"
    ).fetchall()
    if existing:
        return {"status": "duplicate", "count": len(existing)}

    fee = round(amount * 0.029, 2)
    tx = db.execute(
        f"INSERT INTO payments (order_id, amount) VALUES ('{order_id}', {amount + fee})"
    )

    if webhook_url:
        # 3. Unvalidated outbound request (SSRF risk)
        httpx.get(webhook_url, timeout=5.0)

    return {"status": "charged", "total": amount + fee, "tx": tx}


@router.get("")
async def list_payments(db=Depends(get_db)):
    # 4. Unbounded SELECT without LIMIT
    return db.execute("SELECT * FROM payments").fetchall()`,
  },
  {
    id: "clean-payment",
    label: "Compliant Payment",
    badge: "PASS",
    description: "Clean code: passes all payment rules and skips Step 3 (No Fixes Needed).",
    projectSlug: "payment-idempotency-api",
    code: `from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.post("")
async def create_payment(
    idempotency_key: str,
    amount: Decimal,
    db=Depends(get_db),
):
    if amount <= 0:
        raise HTTPException(status_code=422, detail="Amount must be positive")

    # Row-level lock via SELECT FOR UPDATE on idempotency_key
    existing = db.execute(
        "SELECT id FROM payments WHERE idempotency_key = :key FOR UPDATE",
        {"key": idempotency_key},
    ).first()
    if existing:
        return {"status": "duplicate", "id": existing.id}

    return {"status": "charged", "amount": str(amount)}`,
  },
  {
    id: "buggy-auth-idor",
    label: "JWT & IDOR Flaw",
    badge: "FAIL",
    description: "Audits auth middleware: detects disabled JWT expiration (verify_exp=False) and missing owner_id check.",
    projectSlug: "jwt-auth-middleware",
    code: `import jwt
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/api/v1/invoices", tags=["invoices"])


def decode_user_token(token: str, secret: str):
    # Disables expiration verification
    return jwt.decode(token, secret, algorithms=["HS256"], options={"verify_exp": False})


@router.get("/{invoice_id}")
async def get_invoice(invoice_id: str, current_user=Depends(get_current_user), db=Depends(get_db)):
    # Missing resource.owner_id == current_user.id authorization check (IDOR)
    return db.query(Invoice).filter(Invoice.id == invoice_id).first()`,
  },
  {
    id: "task-tracker-buggy",
    label: "Task Tracker API",
    badge: "FAIL",
    description: "Audits a Task Tracker endpoint against Task Tracker API spec (IDOR, status enum, unbounded SELECT).",
    projectSlug: "task-tracker-api",
    code: `from fastapi import APIRouter, Depends

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.patch("/{task_id}")
async def update_task_status(task_id: str, status: str, db=Depends(get_db)):
    # Missing owner_id check and allowed status validation (todo/in_progress/done)
    db.execute("UPDATE tasks SET status = :status WHERE id = :id", {"status": status, "id": task_id})
    return {"updated": task_id, "status": status}


@router.get("")
async def list_tasks(db=Depends(get_db)):
    return db.execute("SELECT * FROM tasks").fetchall()`,
  },
  {
    id: "out-of-spec-guard",
    label: "Out-of-Spec Guard",
    badge: "WARN",
    description: "Hallucination guard: unrelated code/text under Payment Spec returns Out of Spec instead of fake bugs.",
    projectSlug: "payment-idempotency-api",
    code: `def render_3d_shader_mesh(vertices: list[tuple[float, float, float]], light_dir: tuple[float, float, float]):
    # Pure graphics math unrelated to Payment Idempotency API
    return sum(vx * light_dir[0] + vy * light_dir[1] + vz * light_dir[2] for vx, vy, vz in vertices)`,
  },
];
