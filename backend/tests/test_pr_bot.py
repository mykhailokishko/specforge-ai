from pathlib import Path

import httpx

from app.pr_bot import (
    PR_COMMENT_MARKER,
    filter_unified_diff,
    format_pr_markdown,
    main,
    post_github_pr_comment,
    run_pr_audit,
)


async def test_run_pr_audit_fail_and_pass_formatting(tmp_path: Path):
    buggy_diff = tmp_path / "buggy.diff"
    buggy_diff.write_text(
        "def process_payment(order_id: str, amount: float):\n    return {'ok': True}\n",
        encoding="utf-8",
    )

    report_fail = await run_pr_audit(
        diff_text=buggy_diff.read_text(encoding="utf-8"),
        project_slug="payment-idempotency-api",
    )
    assert report_fail.status == "FAIL"
    md = format_pr_markdown(report_fail, "payment-idempotency-api")
    assert PR_COMMENT_MARKER in md
    assert "Detected Violations" in md
    assert "Suggested Patch Diff" in md
    assert "Generated Pytest Regression Cases" in md


def test_pr_bot_cli_exit_codes(tmp_path: Path):
    buggy_diff = tmp_path / "buggy.diff"
    buggy_diff.write_text(
        "def process_payment(order_id: str, amount: float):\n    return {'ok': True}\n",
        encoding="utf-8",
    )
    exit_fail = main(["--diff-file", str(buggy_diff), "--project", "payment-idempotency-api", "--fail-on-fail"])
    assert exit_fail == 1

    clean_diff = tmp_path / "clean.diff"
    clean_diff.write_text(
        "from decimal import Decimal\n"
        "def process_payment(idempotency_key: str, amount: Decimal):\n"
        "    if amount <= 0: raise ValueError('invalid')\n"
        "    # SELECT FOR UPDATE on idempotency_key\n"
        "    return {'ok': True}\n",
        encoding="utf-8",
    )
    out_md = tmp_path / "comment.md"
    exit_pass = main(
        [
            "--diff-file",
            str(clean_diff),
            "--project",
            "payment-idempotency-api",
            "--output",
            str(out_md),
            "--fail-on-fail",
        ]
    )
    assert exit_pass == 0
    assert "PASS" in out_md.read_text(encoding="utf-8")


async def test_post_github_pr_comment_creates_and_updates():
    calls: list[tuple[str, str]] = []
    existing_comments: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET":
            return httpx.Response(200, json=existing_comments)
        if request.method == "POST":
            return httpx.Response(201, json={"id": 99})
        if request.method == "PATCH":
            return httpx.Response(200, json={"id": 99})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    res1 = await post_github_pr_comment(
        "mykhailokishko/specforge-ai", 12, "tok", f"{PR_COMMENT_MARKER}\nFirst", transport=transport
    )
    assert res1 == "created"

    existing_comments.append({"id": 99, "body": f"{PR_COMMENT_MARKER}\nFirst"})
    res2 = await post_github_pr_comment(
        "mykhailokishko/specforge-ai", 12, "tok", f"{PR_COMMENT_MARKER}\nUpdated", transport=transport
    )
    assert res2 == "updated"
    assert ("PATCH", "/repos/mykhailokishko/specforge-ai/issues/comments/99") in calls


def test_filter_unified_diff_includes_and_excludes(tmp_path: Path):
    unified = (
        "diff --git a/backend/tests/test_demo.py b/backend/tests/test_demo.py\n"
        "--- a/backend/tests/test_demo.py\n"
        "+++ b/backend/tests/test_demo.py\n"
        "+def test_bad(): amount: float = 1.0\n"
        "diff --git a/backend/app/api/routes/payments.py b/backend/app/api/routes/payments.py\n"
        "--- a/backend/app/api/routes/payments.py\n"
        "+++ b/backend/app/api/routes/payments.py\n"
        "+def pay(amount: float): pass\n"
    )
    filtered = filter_unified_diff(
        unified,
        include_paths=["backend/app/"],
        exclude_paths=["tests/", "evals/"],
    )
    assert "backend/app/api/routes/payments.py" in filtered
    assert "backend/tests/test_demo.py" not in filtered

    only_tests = tmp_path / "only_tests.diff"
    only_tests.write_text(
        "diff --git a/backend/tests/test_x.py b/backend/tests/test_x.py\n+amount: float\n",
        encoding="utf-8",
    )
    code = main(
        [
            "--diff-file",
            str(only_tests),
            "--include-path",
            "backend/app/",
            "--exclude-path",
            "tests/",
            "--fail-on-fail",
        ]
    )
    assert code == 0


def test_format_pr_markdown_includes_clarifying_questions():
    from app.domain.schemas import AuditReport

    report = AuditReport(
        status="NEEDS_CLARIFICATION",
        compliance_score=45,
        summary="Need more details",
        clarifying_questions=["Which auth model?", "What pagination limit?"],
    )
    md = format_pr_markdown(report, "task-tracker-api")
    assert "NEEDS_CLARIFICATION" in md
    assert "### Clarifying Questions" in md
    assert "- Which auth model?" in md
    assert "- What pagination limit?" in md


def test_should_fail_exit_parity():
    from app.domain.schemas import AuditReport, Telemetry, Violation
    from app.pr_bot import should_fail_exit

    base_telemetry = Telemetry(provider="mock", model_used="deterministic-mock", tool_calls=2, latency_ms=10)
    rep_pass = AuditReport(status="PASS", compliance_score=100, summary="Compliant", telemetry=base_telemetry)
    rep_clarify = AuditReport(
        status="NEEDS_CLARIFICATION",
        compliance_score=45,
        summary="Missing auth and pagination details",
        clarifying_questions=["Which auth model?", "What pagination limit?"],
        telemetry=base_telemetry,
    )
    rep_warn = AuditReport(status="WARN", compliance_score=85, summary="Minor warning", telemetry=base_telemetry)
    rep_fail = AuditReport(status="FAIL", compliance_score=40, summary="Failed audit", telemetry=base_telemetry)
    rep_blocker = AuditReport(
        status="WARN",
        compliance_score=70,
        summary="Blocker present",
        violations=[
            Violation(
                severity="BLOCKER",
                rule_violated="Parameterized SQL",
                explanation="String interpolation in query",
                suggested_fix="Use bound parameters",
                line_hint="line 12",
            )
        ],
        telemetry=base_telemetry,
    )

    assert not should_fail_exit(rep_pass, fail_on_fail=True, fail_on_clarification=False)
    assert not should_fail_exit(rep_pass, fail_on_fail=False, fail_on_clarification=True)
    assert not should_fail_exit(rep_clarify, fail_on_fail=True, fail_on_clarification=False)
    assert should_fail_exit(rep_clarify, fail_on_fail=False, fail_on_clarification=True)
    assert not should_fail_exit(rep_warn, fail_on_fail=True, fail_on_clarification=False)
    assert should_fail_exit(rep_warn, fail_on_fail=False, fail_on_clarification=True)
    assert should_fail_exit(rep_fail, fail_on_fail=True, fail_on_clarification=False)
    assert should_fail_exit(rep_fail, fail_on_fail=False, fail_on_clarification=True)
    assert should_fail_exit(rep_blocker, fail_on_fail=False, fail_on_clarification=True)

    fallback_telemetry = Telemetry(
        provider="mock",
        model_used="deterministic-mock",
        tool_calls=2,
        latency_ms=10,
        fallback_used=True,
    )
    rep_mock_fallback = AuditReport(
        status="FAIL",
        compliance_score=70,
        summary="Mock fallback triggered",
        telemetry=fallback_telemetry,
    )
    assert not should_fail_exit(rep_mock_fallback, fail_on_fail=True, fail_on_clarification=True)
    assert "WARN (Mock Fallback)" in format_pr_markdown(rep_mock_fallback, "payment-idempotency-api")
