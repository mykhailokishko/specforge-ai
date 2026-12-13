from __future__ import annotations

from pathlib import Path

from mcp.server.mcpserver import MCPServer

from app.agent.graph import SpecAuditStateGraph
from app.repositories.session_repo import InMemorySessionRepository
from app.repositories.spec_repo import InMemorySpecRepository
from app.services.llm_client import GeminiLLMClient
from app.services.scrubber import scrub_text
from app.services.seed import (
    DEMO_AUTH_SPEC,
    DEMO_PAYMENT_SPEC,
    DEMO_TASK_TRACKER_SPEC,
    DEMO_WEBHOOK_SPEC,
)

mcp = MCPServer("SpecForge AI")

_inmem_spec_repo = InMemorySpecRepository()
_inmem_sess_repo = InMemorySessionRepository()
_llm_client = GeminiLLMClient()
_seeded = False


async def _ensure_seeded() -> None:
    global _seeded
    if not _seeded:
        await _inmem_spec_repo.upsert_project(
            "payment-idempotency-api",
            "Payment Idempotency API",
            "FinTech payment gateway spec covering idempotency locks, Decimal precision, SQL safety, and SSRF.",
            DEMO_PAYMENT_SPEC,
        )
        await _inmem_spec_repo.upsert_project(
            "jwt-auth-middleware",
            "JWT Auth Middleware",
            "Authentication & authorization spec covering JWT exp/aud checks and IDOR ownership rules.",
            DEMO_AUTH_SPEC,
        )
        await _inmem_spec_repo.upsert_project(
            "task-tracker-api",
            "Task Tracker API",
            "Task management spec covering RBAC ownership, status transition validation, and bounded SQL.",
            DEMO_TASK_TRACKER_SPEC,
        )
        await _inmem_spec_repo.upsert_project(
            "webhook-ingestion-service",
            "Webhook Ingestion Service",
            "Event ingestion spec covering HMAC signatures, replay protection, SSRF allowlists, and deduplication.",
            DEMO_WEBHOOK_SPEC,
        )
        _seeded = True


@mcp.tool()
async def list_spec_projects() -> list[dict[str, object]]:
    """List all indexed specification projects available for auditing."""
    await _ensure_seeded()
    projects = await _inmem_spec_repo.list_projects()
    return [p.model_dump() for p in projects]


@mcp.tool()
async def register_spec(
    slug: str,
    name: str,
    spec_markdown: str,
    description: str = "",
) -> dict[str, object]:
    """Index or update a Markdown specification for compliance auditing."""
    await _ensure_seeded()
    if not slug.strip() or len(slug) > 120:
        raise ValueError("slug must be 1..120 characters")
    if not name.strip() or len(name) > 200:
        raise ValueError("name must be 1..200 characters")
    if not spec_markdown.strip() or len(spec_markdown) > 200_000:
        raise ValueError("spec_markdown must be 1..200000 characters")
    proj = await _inmem_spec_repo.upsert_project(
        slug=slug.strip(),
        name=name.strip(),
        description=description[:1000],
        spec_text=spec_markdown,
    )
    return proj.model_dump()


@mcp.tool()
async def search_spec_rules(project_slug: str, query: str, top_k: int = 5) -> list[dict[str, object]]:
    """Search specification clauses using Hybrid RRF (semantic + keyword)."""
    await _ensure_seeded()
    bounded_k = max(1, min(10, top_k))
    chunks = await _inmem_spec_repo.hybrid_search(project_slug=project_slug, query=query, top_k=bounded_k)
    return [
        {
            "section": c.section_title,
            "similarity_score": c.similarity_score,
            "rrf_score": c.rrf_score,
            "content": c.content,
        }
        for c in chunks
    ]


@mcp.tool()
async def audit_code_snippet(project_slug: str, code_diff: str) -> dict[str, object]:
    """Audit a code snippet or diff against a project's technical specification."""
    await _ensure_seeded()
    if not code_diff.strip() or len(code_diff) > 100_000:
        raise ValueError("code_diff must be 1..100000 characters")
    graph = SpecAuditStateGraph(
        spec_repo=_inmem_spec_repo,
        session_repo=_inmem_sess_repo,
        llm_client=_llm_client,
    )
    report, visited = await graph.run_once(project_slug=project_slug, code_or_task=code_diff)
    data = report.model_dump()
    data["visited_nodes"] = visited
    return data


@mcp.tool()
async def audit_local_file(project_slug: str, file_path: str) -> dict[str, object]:
    """Audit a local workspace file against a project's specification (blocks path traversal)."""
    await _ensure_seeded()
    cwd = Path.cwd().resolve()
    target = (cwd / file_path).resolve() if not Path(file_path).is_absolute() else Path(file_path).resolve()
    if not target.is_relative_to(cwd):
        raise ValueError("file_path must stay within the current workspace directory")
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    content = target.read_text(encoding="utf-8", errors="replace")
    if len(content) > 100_000:
        raise ValueError("File exceeds 100,000 character audit limit")

    result = await audit_code_snippet(project_slug=project_slug, code_diff=content)
    result["file_path"] = str(target.relative_to(cwd))
    return result


@mcp.tool()
async def ask_audit_followup(session_id: str, question: str) -> dict[str, str]:
    """Ask a follow-up question about a previous MCP audit session."""
    await _ensure_seeded()
    if not question.strip() or len(question) > 10_000:
        raise ValueError("question must be 1..10000 characters")
    ctx = await _inmem_sess_repo.get_session(session_id)
    if ctx is None:
        raise ValueError(f"Audit session not found: {session_id}")

    scrubbed_q = scrub_text(question).text
    await _inmem_sess_repo.append_chat(session_id, "user", scrubbed_q)
    reply, model_used = await _llm_client.follow_up_chat(
        ctx.spec_context,
        ctx.code_or_task,
        scrubbed_q,
        history=ctx.history,
    )
    await _inmem_sess_repo.append_chat(session_id, "assistant", reply)
    return {"session_id": session_id, "reply": reply, "model_used": model_used}


if __name__ == "__main__":
    mcp.run()
