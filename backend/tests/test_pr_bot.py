from pathlib import Path

import httpx

from app.pr_bot import (
    PR_COMMENT_MARKER,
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
