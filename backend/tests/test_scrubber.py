from app.services.scrubber import scrub_text


def test_scrub_text_redacts_all_secret_types():
    payload = """
    GEMINI_API_KEY="AIzaSyDummyKeyValue1234567890abcdefghij"
    ANTHROPIC="sk-ant-api03-1234567890abcdefghijklmnop"
    AWS="AKIAIOSFODNN7EXAMPLE"
    TOKEN="Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig123"
    DB="postgresql://user:supersecret99@localhost:5432/app"
    """
    res = scrub_text(payload)
    assert res.redactions >= 5
    for secret in ("AIzaSyDummy", "sk-ant-api03", "AKIAIOSFODNN7EXAMPLE", "supersecret99"):
        assert secret not in res.text


def test_scrub_text_preserves_clean_code():
    clean = "def charge(order_id: str, idempotency_key: str) -> dict:\n    return {'ok': True}\n"
    res = scrub_text(clean)
    assert res.redactions == 0
    assert res.text == clean
