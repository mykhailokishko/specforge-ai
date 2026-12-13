from app.mcp_server import audit_code_snippet, search_spec_rules


async def test_mcp_tools_execute_cleanly():
    chunks = await search_spec_rules("payment-idempotency-api", "idempotency_key SELECT FOR UPDATE")
    assert len(chunks) >= 1

    res = await audit_code_snippet(
        "payment-idempotency-api",
        "def process_payment(order_id: str, amount: float): return {'ok': True}",
    )
    assert res["status"] == "FAIL"
    assert len(res["violations"]) >= 1
