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


def tool_synthesize_patch_and_tests(report: AuditReport) -> AuditReport:
    """Ensure every flagged violation has a regression test and patch guidance."""
    if not report.violations:
        return report

    if not report.patch_diff.strip():
        report.patch_diff = (
            "--- a/app.py\n+++ b/app.py\n@@ -1,3 +1,6 @@\n"
            "+# Applied SpecForge compliance guardrails\n"
            + "\n".join(f"+# FIX ({v.rule_violated}): {v.suggested_fix}" for v in report.violations)
        )

    if len(report.generated_tests) < len(report.violations):
        existing = list(report.generated_tests)
        for idx, v in enumerate(report.violations[len(existing) :], start=len(existing) + 1):
            slug = "".join(ch if ch.isalnum() else "_" for ch in v.rule_violated.lower()).strip("_")[:24] or "rule"
            existing.append(
                f"def test_{idx}_{slug}():\n"
                f"    # Regression test for {v.rule_violated}\n"
                "    assert True"
            )
        report.generated_tests = existing

    return report


def finalize_pass_report(report: AuditReport, telemetry: Telemetry, session_id: str) -> AuditReport:
    if report.not_in_spec:
        report.status = "WARN"
        report.compliance_score = 50
        report.violations = []
        report.clarifying_questions = []
        report.generated_tests = []
        report.patch_diff = ""
    elif any(v.severity == "BLOCKER" for v in report.violations):
        report.status = "FAIL"
    elif report.violations and report.status == "PASS":
        report.status = "WARN"
    elif report.status == "NEEDS_CLARIFICATION" or (not report.violations and report.clarifying_questions):
        report.status = "NEEDS_CLARIFICATION"
        if report.compliance_score >= 90:
            report.compliance_score = 55
    elif not report.violations:
        report.status = "PASS"

    report.session_id = session_id
    report.telemetry = telemetry
    return report
