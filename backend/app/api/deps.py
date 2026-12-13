from __future__ import annotations

from app.repositories.session_repo import PostgresSessionRepository
from app.repositories.spec_repo import PostgresSpecRepository
from app.services.llm_client import GeminiLLMClient

_spec_repo = PostgresSpecRepository()
_session_repo = PostgresSessionRepository()
_llm_client = GeminiLLMClient()


def get_spec_repo():
    return _spec_repo


def get_session_repo():
    return _session_repo


def get_llm_client() -> GeminiLLMClient:
    return _llm_client
