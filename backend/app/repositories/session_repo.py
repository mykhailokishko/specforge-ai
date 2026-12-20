from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import select

from app.core.database import get_session_factory
from app.domain.models import AuditCheckpoint, AuditSession, ChatMessage


@dataclass
class SessionContext:
    session_id: str
    project_slug: str
    code_or_task: str
    spec_context: str
    history: list[tuple[str, str]] = field(default_factory=list)
    final_report_json: dict | None = None
    visited_nodes: list[str] = field(default_factory=list)
    trace_spans: list[dict] = field(default_factory=list)


class InMemorySessionRepository:
    def __init__(self) -> None:
        self.sessions: dict[str, SessionContext] = {}
        self.checkpoints: dict[str, list[dict]] = {}

    async def create_session(self, project_slug: str, code_or_task: str, spec_context: str) -> str:
        sid = str(uuid.uuid4())
        self.sessions[sid] = SessionContext(
            session_id=sid,
            project_slug=project_slug,
            code_or_task=code_or_task,
            spec_context=spec_context,
        )
        self.checkpoints[sid] = []
        return sid

    async def save_checkpoint(
        self, session_id: str, node_name: str, state_json: dict, trace_spans: list[dict]
    ) -> None:
        self.checkpoints.setdefault(session_id, []).append(
            {"node_name": node_name, "state_json": state_json, "trace_spans": trace_spans}
        )

    async def get_session(self, session_id: str) -> SessionContext | None:
        return self.sessions.get(session_id)

    async def get_session_detail(self, session_id: str) -> SessionContext | None:
        ctx = self.sessions.get(session_id)
        if ctx is None:
            return None
        cps = self.checkpoints.get(session_id, [])
        visited = [str(cp["node_name"]) for cp in cps if cp.get("node_name")]
        spans = list(cps[-1].get("trace_spans", [])) if cps else []
        return SessionContext(
            session_id=ctx.session_id,
            project_slug=ctx.project_slug,
            code_or_task=ctx.code_or_task,
            spec_context=ctx.spec_context,
            history=list(ctx.history),
            final_report_json=ctx.final_report_json,
            visited_nodes=visited,
            trace_spans=spans,
        )

    async def append_chat(self, session_id: str, role: str, content: str) -> None:
        if session_id in self.sessions:
            self.sessions[session_id].history.append((role, content))

    async def save_final_report(self, session_id: str, report_json: dict) -> None:
        if session_id in self.sessions:
            self.sessions[session_id].final_report_json = report_json


class PostgresSessionRepository:
    async def create_session(self, project_slug: str, code_or_task: str, spec_context: str) -> str:
        factory = get_session_factory()
        async with factory() as db:
            sess = AuditSession(
                project_slug=project_slug,
                code_or_task=code_or_task,
                spec_context=spec_context,
            )
            db.add(sess)
            await db.commit()
            return str(sess.id)

    async def save_checkpoint(
        self, session_id: str, node_name: str, state_json: dict, trace_spans: list[dict]
    ) -> None:
        factory = get_session_factory()
        async with factory() as db:
            cp = AuditCheckpoint(
                session_id=uuid.UUID(session_id),
                node_name=node_name,
                state_json=state_json,
                trace_spans=trace_spans,
            )
            db.add(cp)
            await db.commit()

    async def get_session(self, session_id: str) -> SessionContext | None:
        try:
            uid = uuid.UUID(session_id)
        except ValueError:
            return None
        factory = get_session_factory()
        async with factory() as db:
            sess = await db.scalar(select(AuditSession).where(AuditSession.id == uid))
            if not sess:
                return None
            msgs = (
                await db.execute(
                    select(ChatMessage).where(ChatMessage.session_id == uid).order_by(ChatMessage.created_at.asc())
                )
            ).scalars().all()
            return SessionContext(
                session_id=str(sess.id),
                project_slug=sess.project_slug,
                code_or_task=sess.code_or_task,
                spec_context=sess.spec_context,
                history=[(m.role, m.content) for m in msgs],
                final_report_json=sess.final_report_json,
            )

    async def get_session_detail(self, session_id: str) -> SessionContext | None:
        try:
            uid = uuid.UUID(session_id)
        except ValueError:
            return None
        factory = get_session_factory()
        async with factory() as db:
            sess = await db.scalar(select(AuditSession).where(AuditSession.id == uid))
            if not sess:
                return None
            msgs = (
                await db.execute(
                    select(ChatMessage).where(ChatMessage.session_id == uid).order_by(ChatMessage.created_at.asc())
                )
            ).scalars().all()
            cps = (
                await db.execute(
                    select(AuditCheckpoint)
                    .where(AuditCheckpoint.session_id == uid)
                    .order_by(AuditCheckpoint.created_at.asc())
                )
            ).scalars().all()
            visited = [cp.node_name for cp in cps if cp.node_name]
            spans = list(cps[-1].trace_spans or []) if cps else []
            return SessionContext(
                session_id=str(sess.id),
                project_slug=sess.project_slug,
                code_or_task=sess.code_or_task,
                spec_context=sess.spec_context,
                history=[(m.role, m.content) for m in msgs],
                final_report_json=sess.final_report_json,
                visited_nodes=visited,
                trace_spans=spans,
            )

    async def append_chat(self, session_id: str, role: str, content: str) -> None:
        factory = get_session_factory()
        async with factory() as db:
            db.add(ChatMessage(session_id=uuid.UUID(session_id), role=role, content=content))
            await db.commit()

    async def save_final_report(self, session_id: str, report_json: dict) -> None:
        factory = get_session_factory()
        async with factory() as db:
            sess = await db.scalar(select(AuditSession).where(AuditSession.id == uuid.UUID(session_id)))
            if sess is not None:
                sess.final_report_json = report_json
                await db.commit()
