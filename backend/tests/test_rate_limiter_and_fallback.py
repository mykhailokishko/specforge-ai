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
        if model_name == "gemini-4-hydrogen":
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
    assert res.telemetry.model_used == "gemini-3.5-flash-lite"
    assert "gemini-4-hydrogen" in calls and "gemini-3.5-flash-lite" in calls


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


async def test_gemini_timeout_triggers_retries_and_mock_fallback():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    calls: list[str] = []

    async def slow_call(model_name: str, prompt: str):
        calls.append(model_name)
        await asyncio.sleep(0.2)
        raise TimeoutError("simulated timeout")

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch("app.services.llm_client.settings.gemini_max_retries", 2),
        patch("app.services.llm_client.settings.gemini_allow_mock_fallback", True),
        patch.object(client, "_call_gemini_structured", side_effect=slow_call),
    ):
        res = await client.audit_code("Payment spec idempotency", "def pay(amount: float): pass")

    assert len(calls) == 4  # 2 retries on primary + 2 retries on fallback model
    assert res.telemetry.fallback_used is True
    assert res.telemetry.model_used == "deterministic-mock"
    assert res.report.status == "FAIL"
    assert all("&" not in t.splitlines()[0] for t in res.report.generated_tests)
    assert any(t.startswith("def test_1_payment_idempotency_lock():") for t in res.report.generated_tests)


async def test_gemini_unavailable_exhausts_retries_and_falls_back_to_mock():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    calls: list[str] = []

    async def unavailable_call(model_name: str, prompt: str):
        calls.append(model_name)
        raise RuntimeError("503 Service Unavailable")

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch("app.services.llm_client.settings.gemini_max_retries", 3),
        patch("app.services.llm_client.settings.gemini_allow_mock_fallback", True),
        patch.object(client, "_call_gemini_structured", side_effect=unavailable_call),
    ):
        res = await client.audit_code("Payment spec idempotency", "def pay(amount: float): pass")

    assert len(calls) == 6  # 3 retries on primary + 3 retries on lite fallback
    assert res.telemetry.fallback_used is True
    assert res.telemetry.model_used == "deterministic-mock"


async def test_mock_follow_up_chat_handles_vague_and_specific_questions():
    from app.services.llm_client import MockDeterministicLLMClient

    mock = MockDeterministicLLMClient()
    spec = "# Payment API\n## Idempotency Keys\nRequire idempotency keys.\n## Decimal Money\nUse Decimal."

    vague_reply, vague_model = await mock.follow_up_chat(spec, "def pay(): pass", "i want to do")
    assert vague_model == "deterministic-mock"
    assert "chars" not in vague_reply
    assert "offline mock mode" in vague_reply
    assert "How do I fix" in vague_reply

    spec_reply, spec_model = await mock.follow_up_chat(
        spec, "def pay(amount: float): pass", "How should I handle Decimal money?"
    )
    assert spec_model == "deterministic-mock"
    assert "chars" not in spec_reply
    assert "Idempotency Keys" in spec_reply
    assert "offline mock mode" in spec_reply


async def test_gemini_follow_up_chat_notes_fallback_on_error():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    class BrokenInteractions:
        def create(self, **kwargs):
            raise RuntimeError("503 Service Unavailable")

    class BrokenClient:
        interactions = BrokenInteractions()

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch("app.services.llm_client.settings.gemini_allow_mock_fallback", True),
        patch.object(client, "_build_client", return_value=BrokenClient()),
    ):
        reply, model_used = await client.follow_up_chat("# Spec\nUse Decimal.", "def pay(): pass", "i want to do")

    assert model_used == "deterministic-mock"
    assert "Gemini call failed or timed out" in reply


async def test_fallback_cache_ttl_expires_and_retries_live_gemini():
    cache = AuditResponseCache()
    key = cache.make_key("Spec X", "def foo(): pass")
    await cache.set(key, AuditReport(status="WARN", compliance_score=50, summary="mocked"), ttl_sec=0.05)
    assert await cache.get(key) is not None
    await asyncio.sleep(0.08)
    assert await cache.get(key) is None


async def test_cooldown_short_circuits_spam_with_mock_explanation():
    cache = AuditResponseCache()
    limiter = SlidingWindowRateLimiter(max_requests=100, window_seconds=1.0, min_interval=0.0)
    client = GeminiLLMClient(rate_limiter=limiter, cache=cache)

    calls = 0

    async def always_429(model_name: str, prompt: str):
        nonlocal calls
        calls += 1
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    with (
        patch("app.services.llm_client.settings.llm_provider", "gemini"),
        patch("app.services.llm_client.settings.gemini_api_key", "fake-key"),
        patch("app.services.llm_client.settings.gemini_max_retries", 1),
        patch("app.services.llm_client.settings.gemini_cooldown_threshold", 1),
        patch("app.services.llm_client.settings.gemini_cooldown_sec", 30.0),
        patch("app.services.llm_client.settings.gemini_allow_mock_fallback", True),
        patch.object(client, "_call_gemini_structured", side_effect=always_429),
    ):
        first = await client.audit_code("Payment spec idempotency", "def pay_a(): pass")
        calls_after_first = calls
        second = await client.audit_code("Payment spec idempotency", "def pay_b(): pass")

    assert first.telemetry.fallback_used is True
    assert first.telemetry.model_used == "deterministic-mock"
    assert "[Mock fallback:" in first.report.summary
    assert second.telemetry.fallback_used is True
    assert second.telemetry.model_used == "deterministic-mock"
    assert "cooldown active" in second.report.summary
    assert calls == calls_after_first  # second request did not hammer Gemini

