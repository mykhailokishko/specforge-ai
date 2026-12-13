from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.agent.graph import SpecAuditStateGraph
from app.api.deps import get_llm_client, get_session_repo, get_spec_repo
from app.domain.schemas import AuditReport, AuditRequest, ChatRequest, ChatResponse
from app.services.scrubber import scrub_text

router = APIRouter(prefix="/api/v1/audits", tags=["audits"])


@router.post("/stream")
async def stream_audit(
    body: AuditRequest,
    spec_repo=Depends(get_spec_repo),
    session_repo=Depends(get_session_repo),
    llm=Depends(get_llm_client),
) -> StreamingResponse:
    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=session_repo, llm_client=llm)
    return StreamingResponse(
        graph.run_stream(project_slug=body.project_slug, code_or_task=body.code_or_task),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("", response_model=AuditReport)
async def run_audit_sync(
    body: AuditRequest,
    spec_repo=Depends(get_spec_repo),
    session_repo=Depends(get_session_repo),
    llm=Depends(get_llm_client),
) -> AuditReport:
    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=session_repo, llm_client=llm)
    report, _ = await graph.run_once(project_slug=body.project_slug, code_or_task=body.code_or_task)
    return report


@router.post("/{session_id}/chat", response_model=ChatResponse)
async def follow_up_chat(
    session_id: str,
    body: ChatRequest,
    session_repo=Depends(get_session_repo),
    llm=Depends(get_llm_client),
) -> ChatResponse:
    try:
        ctx = await session_repo.get_session(session_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Session lookup failed") from exc
    if ctx is None:
        raise HTTPException(status_code=404, detail="Audit session not found")
    scrubbed_msg = scrub_text(body.message).text
    try:
        await session_repo.append_chat(session_id, "user", scrubbed_msg)
    except Exception:
        pass
    try:
        reply, model_used = await llm.follow_up_chat(
            ctx.spec_context,
            ctx.code_or_task,
            scrubbed_msg,
            history=ctx.history,
        )
    except Exception:
        reply = "Fallback reply (LLM temporarily unavailable). Review the flagged violations above."
        model_used = "deterministic-mock"
    try:
        await session_repo.append_chat(session_id, "assistant", reply)
    except Exception:
        pass
    return ChatResponse(session_id=session_id, reply=reply, model_used=model_used)
