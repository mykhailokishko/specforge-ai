from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any, Protocol

from app.agent.state import AgentState
from app.agent.tools import (
    finalize_pass_report,
    tool_audit_and_generate,
    tool_search_spec_rules,
    tool_synthesize_patch_and_tests,
)
from app.domain.schemas import AuditReport, TraceSpan
from app.repositories.spec_repo import RetrievedChunk
from app.services.langfuse_hook import schedule_langfuse_export
from app.services.llm_client import GeminiLLMClient
from app.services.scrubber import scrub_text


class SpecRepoLike(Protocol):
    async def hybrid_search(
        self, project_slug: str, query: str, top_k: int = 5, threshold: float | None = None
    ) -> list[RetrievedChunk]: ...


class SessionRepoLike(Protocol):
    async def create_session(self, project_slug: str, code_or_task: str, spec_context: str) -> str: ...
    async def save_checkpoint(
        self, session_id: str, node_name: str, state_json: dict, trace_spans: list[dict]
    ) -> None: ...


def format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


class SpecAuditStateGraph:
    """Explicit async State Graph:
    RetrieveSpec -> AuditCodeDiff -> [Conditional Edge] -> GeneratePatchAndTests | FinalizePassReport
    """

    def __init__(
        self,
        spec_repo: SpecRepoLike,
        session_repo: SessionRepoLike,
        llm_client: GeminiLLMClient | None = None,
    ) -> None:
        self.spec_repo = spec_repo
        self.session_repo = session_repo
        self.llm = llm_client or GeminiLLMClient()

    async def run_stream(self, project_slug: str, code_or_task: str) -> AsyncIterator[str]:
        try:
            async for frame in self._run_stream_inner(project_slug, code_or_task):
                yield frame
        except RuntimeError as exc:
            yield format_sse("error", {"detail": str(exc)})
        except Exception as exc:
            yield format_sse("error", {"detail": f"Audit pipeline failed: {type(exc).__name__}"})

    async def _run_stream_inner(self, project_slug: str, code_or_task: str) -> AsyncIterator[str]:
        scrubbed = scrub_text(code_or_task)
        state = AgentState(
            session_id="",
            project_slug=project_slug,
            raw_code_or_task=code_or_task,
            scrubbed_code_or_task=scrubbed.text,
            redactions=scrubbed.redactions,
        )

        # Node 1: RetrieveSpec
        t0 = time.perf_counter()
        yield format_sse("node_started", {"node": "RetrieveSpec", "project_slug": project_slug})
        chunks = await tool_search_spec_rules(self.spec_repo, project_slug, scrubbed.text, top_k=5)
        state.retrieved_chunks = chunks
        state.spec_context = "\n\n".join(f"[{c.section_title}]\n{c.content}" for c in chunks)
        state.visited_nodes.append("RetrieveSpec")

        state.session_id = await self.session_repo.create_session(
            project_slug=project_slug,
            code_or_task=scrubbed.text,
            spec_context=state.spec_context,
        )

        top_sim = chunks[0].similarity_score if chunks else 0.0
        span1 = TraceSpan(
            trace_id=str(uuid.uuid4()),
            node="RetrieveSpec",
            tool="search_spec_rules",
            similarity_score=top_sim,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            detail=f"Retrieved {len(chunks)} chunks via Hybrid RRF",
        )
        state.trace_spans.append(span1)
        await self.session_repo.save_checkpoint(
            state.session_id,
            "RetrieveSpec",
            {"chunks": len(chunks), "redactions": state.redactions},
            [span1.model_dump()],
        )
        yield format_sse("trace_span", span1.model_dump())
        for c in chunks:
            yield format_sse(
                "chunk_retrieved",
                {"section": c.section_title, "similarity_score": c.similarity_score, "rrf_score": c.rrf_score},
            )

        # Node 2: AuditCodeDiff (with SSE keepalive every 2s so proxies never drop idle streams)
        t1 = time.perf_counter()
        yield format_sse("node_started", {"node": "AuditCodeDiff"})
        audit_task = asyncio.create_task(
            tool_audit_and_generate(
                self.llm, state.spec_context, state.scrubbed_code_or_task, state.redactions
            )
        )
        while not audit_task.done():
            done_set, _ = await asyncio.wait({audit_task}, timeout=2.0)
            if not done_set:
                yield ": keepalive\n\n"
        llm_res = await audit_task
        state.visited_nodes.append("AuditCodeDiff")
        if llm_res.telemetry.rate_limit_wait_ms > 0:
            yield format_sse("rate_limit_wait", {"wait_ms": llm_res.telemetry.rate_limit_wait_ms})

        span2 = TraceSpan(
            trace_id=str(uuid.uuid4()),
            node="AuditCodeDiff",
            tool="generate_structured_verdict",
            latency_ms=int((time.perf_counter() - t1) * 1000),
            detail=f"Model={llm_res.telemetry.model_used}, violations={len(llm_res.report.violations)}",
        )
        state.trace_spans.append(span2)
        yield format_sse("trace_span", span2.model_dump())

        # Conditional Edge: violations > 0 -> GeneratePatchAndTests else FinalizePassReport
        if len(llm_res.report.violations) > 0:
            t2 = time.perf_counter()
            yield format_sse("node_started", {"node": "GeneratePatchAndTests"})
            llm_res.report = tool_synthesize_patch_and_tests(llm_res.report)
            state.visited_nodes.append("GeneratePatchAndTests")
            span3 = TraceSpan(
                trace_id=str(uuid.uuid4()),
                node="GeneratePatchAndTests",
                tool="patch_and_test_synthesizer",
                latency_ms=int((time.perf_counter() - t2) * 1000),
                detail=f"Synthesized patch & {len(llm_res.report.generated_tests)} regression tests",
            )
            state.trace_spans.append(span3)
            yield format_sse("trace_span", span3.model_dump())

        # Final Node: FinalizePassReport
        t3 = time.perf_counter()
        yield format_sse("node_started", {"node": "FinalizePassReport"})
        state.visited_nodes.append("FinalizePassReport")
        final_report = finalize_pass_report(llm_res.report, llm_res.telemetry, state.session_id)
        state.report = final_report

        span4 = TraceSpan(
            trace_id=str(uuid.uuid4()),
            node="FinalizePassReport",
            tool="report_validator",
            latency_ms=int((time.perf_counter() - t3) * 1000),
            detail=(
                f"Finalized {final_report.status} "
                f"(score={final_report.compliance_score}, not_in_spec={final_report.not_in_spec})"
            ),
        )
        state.trace_spans.append(span4)
        yield format_sse("trace_span", span4.model_dump())

        await self.session_repo.save_checkpoint(
            state.session_id,
            "FinalizePassReport",
            {"visited_nodes": state.visited_nodes, "status": final_report.status},
            [s.model_dump() for s in state.trace_spans],
        )
        if hasattr(self.session_repo, "save_final_report"):
            await self.session_repo.save_final_report(state.session_id, final_report.model_dump())
        schedule_langfuse_export(state.session_id, state.trace_spans)
        yield format_sse("final_report", final_report.model_dump())

    async def run_once(self, project_slug: str, code_or_task: str) -> tuple[AuditReport, list[str]]:
        """Non-streaming helper for MCP tools, tests, and evals."""
        report: AuditReport | None = None
        visited: list[str] = []
        async for frame in self.run_stream(project_slug, code_or_task):
            if frame.startswith("event: node_started"):
                line = frame.splitlines()[1].removeprefix("data: ")
                visited.append(json.loads(line)["node"])
            elif frame.startswith("event: error"):
                line = frame.splitlines()[1].removeprefix("data: ")
                detail = json.loads(line).get("detail", "Audit stream failed")
                raise RuntimeError(str(detail))
            elif frame.startswith("event: final_report"):
                line = frame.splitlines()[1].removeprefix("data: ")
                report = AuditReport.model_validate_json(line)
        if report is None:
            raise RuntimeError("Audit stream ended without final_report event")
        return report, visited
