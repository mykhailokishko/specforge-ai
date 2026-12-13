from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "specforge-backend",
        "llm_provider": settings.llm_provider,
        "primary_model": settings.gemini_primary_model,
    }
