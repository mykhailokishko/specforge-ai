from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.agent.graph import SpecAuditStateGraph
from app.repositories.session_repo import InMemorySessionRepository
from app.repositories.spec_repo import InMemorySpecRepository
from app.services.seed import DEMO_AUTH_SPEC, DEMO_PAYMENT_SPEC

mcp = MCPServer("SpecForge AI")

_inmem_spec_repo = InMemorySpecRepository()
_inmem_sess_repo = InMemorySessionRepository()
_seeded = False


async def _ensure_seeded() -> None:
    global _seeded
    if not _seeded:
        await _inmem_spec_repo.upsert_project(
            "payment-idempotency-api", "Payment Idempotency API", "", DEMO_PAYMENT_SPEC
        )
        await _inmem_spec_repo.upsert_project(
            "jwt-auth-middleware", "JWT Auth Middleware", "", DEMO_AUTH_SPEC
        )
        _seeded = True


@mcp.tool()
async def search_spec_rules(project_slug: str, query: str) -> list[dict[str, object]]:
    """Search specification clauses using Hybrid RRF (semantic + keyword)."""
    await _ensure_seeded()
    chunks = await _inmem_spec_repo.hybrid_search(project_slug=project_slug, query=query, top_k=5)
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
    graph = SpecAuditStateGraph(spec_repo=_inmem_spec_repo, session_repo=_inmem_sess_repo)
    report, visited = await graph.run_once(project_slug=project_slug, code_or_task=code_diff)
    data = report.model_dump()
    data["visited_nodes"] = visited
    return data


if __name__ == "__main__":
    mcp.run()
