from __future__ import annotations

from typing import Protocol

from app.domain.schemas import AuditReport, Telemetry
from app.repositories.spec_repo import RetrievedChunk
from app.services.llm_client import GeminiLLMClient, LLMCallResult


class SpecRepoProtocol(Protocol):
    async def hybrid_search(
        self, project_slug: str, query: str, top_k: int = 5, threshold: float | None = None
    ) -> list[RetrievedChunk]: ...


async def tool_search_spec_rules(
    repo: SpecRepoProtocol, project_slug: str, query: str, top_k: int = 5
) -> list[RetrievedChunk]:
    return await repo.hybrid_search(project_slug=project_slug, query=query, top_k=top_k)


async def tool_audit_and_generate(
    llm: GeminiLLMClient,
    spec_context: str,
    scrubbed_code: str,
    redactions: int,
) -> LLMCallResult:
    return await llm.audit_code(spec_context=spec_context, code_or_task=scrubbed_code, redactions=redactions)


def finalize_pass_report(report: AuditReport, telemetry: Telemetry, session_id: str) -> AuditReport:
    report.session_id = session_id
    report.telemetry = telemetry
    return report
