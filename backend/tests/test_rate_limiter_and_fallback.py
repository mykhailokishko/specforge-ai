import asyncio
from unittest.mock import patch

from app.domain.schemas import AuditReport
from app.services.llm_client import AuditResponseCache, GeminiLLMClient
from app.services.rate_limiter import SlidingWindowRateLimiter


async def test_sliding_window_rate_limiter_paces_burst():
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=0.35, min_interval=0.01)
    waits = await asyncio.gather(*(limiter.acquire() for _ in range(5)))
    # First 3 pass immediately (or with min_interval), last 2 must wait for window reset
    assert any(w >= 150 for w in waits), f"Expected throttling wait on burst, got {waits}"


async def test_gemini_fallback_on_429_to_lite_and_mock():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    calls: list[str] = []

    async def fake_gemini(model_name: str, prompt: str):
        calls.append(model_name)
        if model_name == "gemini-2.5-flash":
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return (
            AuditReport(
                status="PASS",
                compliance_score=100,
                summary="Checked by fallback lite model",
            ),
            111,
        )

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch.object(client, "_call_gemini_structured", side_effect=fake_gemini),
    ):
        res = await client.audit_code("Payment spec idempotency", "def pay(): pass")

    assert res.telemetry.fallback_used is True
    assert res.telemetry.model_used == "gemini-2.5-flash-lite"
    assert "gemini-2.5-flash" in calls and "gemini-2.5-flash-lite" in calls


async def test_single_flight_cache_deduplicates_concurrent_identical_requests():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    call_count = 0

    async def slow_gemini(model_name: str, prompt: str):
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.05)
        return AuditReport(status="PASS", compliance_score=95, summary="ok"), 50

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch.object(client, "_call_gemini_structured", side_effect=slow_gemini),
    ):
        results = await asyncio.gather(
            *(client.audit_code("Spec A", "def same_code(): pass") for _ in range(8))
        )

    assert call_count == 1
    assert sum(1 for r in results if r.telemetry.cache_hit) == 7
