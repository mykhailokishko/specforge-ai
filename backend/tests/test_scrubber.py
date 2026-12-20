from app.services.scrubber import scrub_text


def test_scrub_text_redacts_all_secret_types():
    gemini_dummy = "AIza" + "SyDummyKeyValue1234567890abcdefghij"
    gemini_aq_dummy = "AQ." + "AbDummyAuthKeyValue1234567890abcdefghij"
    anthropic_dummy = "sk-ant-" + "api03-1234567890abcdefghijklmnop"
    aws_dummy = "AKIA" + "IOSFODNN7EXAMPLE"
    jwt_dummy = "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxIn0." + "sig123"
    payload = (
        f'GEMINI_API_KEY="{gemini_dummy}"\n'
        f'GEMINI_AUTH_KEY="{gemini_aq_dummy}"\n'
        f'ANTHROPIC="{anthropic_dummy}"\n'
        f'AWS="{aws_dummy}"\n'
        f'TOKEN="Bearer {jwt_dummy}"\n'
        'DB="postgresql://user:supersecret99@localhost:5432/app"\n'
    )
    res = scrub_text(payload)
    assert res.redactions >= 6
    for secret in ("SyDummy", "AbDummyAuthKey", "api03-1234", "IOSFODNN7EXAMPLE", "supersecret99"):
        assert secret not in res.text


def test_scrub_text_preserves_clean_code():
    clean = "def charge(order_id: str, idempotency_key: str) -> dict:\n    return {'ok': True}\n"
    res = scrub_text(clean)
    assert res.redactions == 0
    assert res.text == clean
