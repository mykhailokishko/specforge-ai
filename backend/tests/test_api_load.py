import asyncio

import httpx

from app.api.deps import get_session_repo, get_spec_repo
from app.main import app
from app.repositories.session_repo import InMemorySessionRepository
from app.repositories.spec_repo import InMemorySpecRepository
from app.services.seed import DEMO_PAYMENT_SPEC


async def test_api_concurrent_burst_load():
    spec_repo = InMemorySpecRepository()
    sess_repo = InMemorySessionRepository()
    await spec_repo.upsert_project("payment-idempotency-api", "Payment", "", DEMO_PAYMENT_SPEC)

    app.dependency_overrides[get_spec_repo] = lambda: spec_repo
    app.dependency_overrides[get_session_repo] = lambda: sess_repo

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health_resps = await asyncio.gather(*(client.get("/api/v1/health") for _ in range(20)))
            assert all(r.status_code == 200 for r in health_resps)

            audit_payload = {
                "project_slug": "payment-idempotency-api",
                "code_or_task": "def process_payment(order_id: str, amount: float): return {'ok': True}",
            }
            audit_resps = await asyncio.gather(*(client.post("/api/v1/audits", json=audit_payload) for _ in range(15)))
            assert all(r.status_code == 200 for r in audit_resps)
            first_session = audit_resps[0].json()["session_id"]

            chat_resps = await asyncio.gather(
                *(
                    client.post(f"/api/v1/audits/{first_session}/chat", json={"message": "Why did it fail?"})
                    for _ in range(10)
                )
            )
            assert all(r.status_code == 200 for r in chat_resps)
    finally:
        app.dependency_overrides.clear()
