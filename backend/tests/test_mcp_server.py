from pathlib import Path

import pytest

from app.mcp_server import (
    ask_audit_followup,
    audit_code_snippet,
    audit_local_file,
    list_spec_projects,
    register_spec,
    search_spec_rules,
)


async def test_mcp_tools_execute_cleanly():
    projects = await list_spec_projects()
    slugs = {p["slug"] for p in projects}
    assert {"payment-idempotency-api", "jwt-auth-middleware", "task-tracker-api", "webhook-ingestion-service"} <= slugs

    chunks = await search_spec_rules("payment-idempotency-api", "idempotency_key SELECT FOR UPDATE")
    assert len(chunks) >= 1

    res = await audit_code_snippet(
        "payment-idempotency-api",
        "def process_payment(order_id: str, amount: float): return {'ok': True}",
    )
    assert res["status"] == "FAIL"
    assert len(res["violations"]) >= 1

    followup = await ask_audit_followup(str(res["session_id"]), "How should I fix the amount type?")
    assert followup["session_id"] == res["session_id"]
    assert followup["reply"]


async def test_mcp_register_spec_and_audit_local_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    sample = tmp_path / "handler.py"
    sample.write_text(
        "def handle_webhook(payload: dict):\n    return {'ok': True}\n",
        encoding="utf-8",
    )

    created = await register_spec(
        slug="custom-webhook-spec",
        name="Custom Webhook Spec",
        spec_markdown="# Webhook\n\n## Security\nAll webhook handlers MUST verify hmac.compare_digest.",
    )
    assert created["slug"] == "custom-webhook-spec"

    file_res = await audit_local_file("custom-webhook-spec", "handler.py")
    assert file_res["file_path"] == "handler.py"
    assert file_res["status"] == "FAIL"

    with pytest.raises(ValueError, match="workspace directory"):
        await audit_local_file("custom-webhook-spec", "../outside.py")
