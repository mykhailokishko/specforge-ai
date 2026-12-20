from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Violation(BaseModel):
    severity: Literal["BLOCKER", "WARNING", "SUGGESTION"]
    rule_violated: str
    explanation: str
    suggested_fix: str
    line_hint: str = ""


class Telemetry(BaseModel):
    provider: str = "mock"
    model_used: str = "deterministic-mock"
    tool_calls: int = 0
    tokens_used: int = 0
    latency_ms: int = 0
    rate_limit_wait_ms: int = 0
    fallback_used: bool = False
    cache_hit: bool = False
    redactions: int = 0


class TraceSpan(BaseModel):
    trace_id: str
    node: str
    tool: str | None = None
    similarity_score: float | None = None
    latency_ms: int = 0
    detail: str = ""


class AuditReport(BaseModel):
    session_id: str = ""
    status: Literal["PASS", "WARN", "FAIL", "NEEDS_CLARIFICATION"]
    compliance_score: int = Field(ge=0, le=100)
    not_in_spec: bool = False
    summary: str
    violations: list[Violation] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    generated_tests: list[str] = Field(default_factory=list)
    patch_diff: str = ""
    telemetry: Telemetry = Field(default_factory=Telemetry)


class ProjectCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    spec_text: str = Field(min_length=1, max_length=200_000)


class ProjectOut(BaseModel):
    id: str
    slug: str
    name: str
    description: str
    chunk_count: int = 0


class AuditRequest(BaseModel):
    project_slug: str = Field(default="payment-idempotency-api", min_length=1, max_length=120)
    code_or_task: str = Field(min_length=1, max_length=100_000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10_000)


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    model_used: str


class SessionDetailTurn(BaseModel):
    role: str
    content: str


class SessionDetailResponse(BaseModel):
    session_id: str
    project_slug: str
    code_or_task: str
    final_report: AuditReport | None = None
    visited_nodes: list[str] = Field(default_factory=list)
    trace_spans: list[TraceSpan] = Field(default_factory=list)
    chat_history: list[SessionDetailTurn] = Field(default_factory=list)
