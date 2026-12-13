from __future__ import annotations

import asyncio

import httpx

from app.core.config import settings
from app.domain.schemas import TraceSpan


async def emit_langfuse_spans(session_id: str, spans: list[TraceSpan]) -> None:
    """Optional background trace export to Langfuse Cloud when keys are configured."""
    if not settings.langfuse_public_key or not settings.langfuse_secret_key or not spans:
        return

    payload = {
        "batch": [
            {
                "id": s.trace_id,
                "type": "span-create",
                "body": {
                    "traceId": session_id,
                    "name": s.node,
                    "metadata": {
                        "tool": s.tool,
                        "similarity_score": s.similarity_score,
                        "latency_ms": s.latency_ms,
                        "detail": s.detail,
                    },
                },
            }
            for s in spans
        ]
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(
                f"{settings.langfuse_host.rstrip('/')}/api/public/ingestion",
                json=payload,
                auth=(settings.langfuse_public_key, settings.langfuse_secret_key),
            )
    except Exception:
        pass


def schedule_langfuse_export(session_id: str, spans: list[TraceSpan]) -> None:
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        asyncio.create_task(emit_langfuse_spans(session_id, spans))
