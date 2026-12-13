from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.schemas import AuditReport, TraceSpan
from app.repositories.spec_repo import RetrievedChunk


@dataclass
class AgentState:
    session_id: str
    project_slug: str
    raw_code_or_task: str
    scrubbed_code_or_task: str
    redactions: int = 0
    retrieved_chunks: list[RetrievedChunk] = field(default_factory=list)
    spec_context: str = ""
    report: AuditReport | None = None
    trace_spans: list[TraceSpan] = field(default_factory=list)
    visited_nodes: list[str] = field(default_factory=list)
