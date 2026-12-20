from pathlib import Path

import httpx
import pytest

import app.mcp_server as mcp_mod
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


async def test_mcp_backend_mode_proxies_to_specforge_api(monkeypatch: pytest.MonkeyPatch):
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET" and request.url.path == "/api/v1/projects":
            return httpx.Response(200, json=[{"slug": "remote-spec", "name": "Remote Spec"}])
        if request.method == "POST" and request.url.path == "/api/v1/projects":
            return httpx.Response(200, json={"slug": "new-spec", "name": "New Spec"})
        if request.method == "POST" and request.url.path == "/api/v1/audits":
            return httpx.Response(
                200,
                json={"session_id": "remote-sess-1", "status": "PASS", "compliance_score": 100},
            )
        if request.method == "POST" and request.url.path == "/api/v1/audits/remote-sess-1/chat":
            return httpx.Response(
                200,
                json={"session_id": "remote-sess-1", "reply": "Looks clean.", "model_used": "gemini-4-hydrogen"},
            )
        return httpx.Response(404)

    monkeypatch.setenv("SPECFORGE_API_URL", "http://gateway:8080")
    monkeypatch.setattr(mcp_mod, "_http_transport", httpx.MockTransport(handler))

    projects = await list_spec_projects()
    assert projects == [{"slug": "remote-spec", "name": "Remote Spec"}]

    created = await register_spec("new-spec", "New Spec", "# Spec\nRule 1.")
    assert created["slug"] == "new-spec"

    audit = await audit_code_snippet("new-spec", "def ok(): return True")
    assert audit["session_id"] == "remote-sess-1"
    assert audit["status"] == "PASS"

    reply = await ask_audit_followup("remote-sess-1", "Any issues?")
    assert reply["reply"] == "Looks clean."
    assert calls == [
        ("GET", "/api/v1/projects"),
        ("POST", "/api/v1/projects"),
        ("POST", "/api/v1/audits"),
        ("POST", "/api/v1/audits/remote-sess-1/chat"),
    ]
