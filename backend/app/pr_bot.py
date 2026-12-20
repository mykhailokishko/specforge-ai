from __future__ import annotations

import argparse
import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx

from app.agent.graph import SpecAuditStateGraph
from app.domain.schemas import AuditReport
from app.repositories.session_repo import InMemorySessionRepository
from app.repositories.spec_repo import InMemorySpecRepository
from app.services.seed import (
    DEMO_AUTH_SPEC,
    DEMO_PAYMENT_SPEC,
    DEMO_TASK_TRACKER_SPEC,
    DEMO_WEBHOOK_SPEC,
)

PR_COMMENT_MARKER = "<!-- specforge-pr-bot -->"
_DIFF_HEADER_RE = re.compile(r"^diff --git a/.+? b/(.+)$", re.MULTILINE)


def filter_unified_diff(
    diff_text: str,
    include_paths: list[str] | None = None,
    exclude_paths: list[str] | None = None,
) -> str:
    """Filter a unified git diff to only relevant source paths."""
    if not diff_text.strip() or "diff --git " not in diff_text:
        return diff_text

    includes = [p.strip().lstrip("./") for p in (include_paths or []) if p.strip()]
    excludes = [p.strip().lstrip("./") for p in (exclude_paths or []) if p.strip()]
    if not includes and not excludes:
        return diff_text

    sections = re.split(r"(?=^diff --git )", diff_text, flags=re.MULTILINE)
    kept: list[str] = []
    for sec in sections:
        if not sec.strip():
            continue
        m = _DIFF_HEADER_RE.match(sec)
        if not m:
            continue
        file_path = m.group(1).strip()
        if includes and not any(file_path.startswith(inc) or inc in file_path for inc in includes):
            continue
        if excludes and any(exc in file_path for exc in excludes):
            continue
        kept.append(sec)

    return "".join(kept)


def format_pr_markdown(report: AuditReport, project_slug: str) -> str:
    """Render an AuditReport as a GitHub Pull Request review comment."""
    is_mock_fallback = report.telemetry.fallback_used and report.telemetry.model_used == "deterministic-mock"
    badge = (
        "WARN (Mock Fallback)"
        if is_mock_fallback
        else ("PASS" if report.status == "PASS" else ("WARN (Out of Spec)" if report.not_in_spec else report.status))
    )
    lines: list[str] = [
        PR_COMMENT_MARKER,
        f"## SpecForge AI PR Audit — `{badge}` ({report.compliance_score}/100)",
        "",
        f"**Specification:** `{project_slug}` · **Model:** `{report.telemetry.model_used}` · "
        f"**Redactions:** {report.telemetry.redactions}",
        "",
        report.summary,
        "",
    ]

    if report.clarifying_questions:
        lines.append("### Clarifying Questions")
        lines.append("")
        for q in report.clarifying_questions:
            lines.append(f"- {q}")
        lines.append("")

    if report.violations:
        lines.append("### Detected Violations")
        lines.append("")
        for v in report.violations:
            hint = f" (`{v.line_hint}`)" if v.line_hint else ""
            lines.append(f"- **[{v.severity}] {v.rule_violated}**{hint}: {v.explanation}")
            lines.append(f"  - *Suggested fix:* {v.suggested_fix}")
        lines.append("")

    if report.patch_diff.strip():
        lines.extend(
            [
                "<details>",
                "<summary>Suggested Patch Diff</summary>",
                "",
                "```diff",
                report.patch_diff.strip(),
                "```",
                "</details>",
                "",
            ]
        )

    if report.generated_tests:
        lines.extend(
            [
                "<details>",
                f"<summary>Generated Pytest Regression Cases ({len(report.generated_tests)})</summary>",
                "",
                "```python",
                "\n\n".join(report.generated_tests),
                "```",
                "</details>",
                "",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


async def _build_seeded_repo(spec_file: Path | None, project_slug: str) -> InMemorySpecRepository:
    repo = InMemorySpecRepository()
    await repo.upsert_project("payment-idempotency-api", "Payment Idempotency API", "", DEMO_PAYMENT_SPEC)
    await repo.upsert_project("jwt-auth-middleware", "JWT Auth Middleware", "", DEMO_AUTH_SPEC)
    await repo.upsert_project("task-tracker-api", "Task Tracker API", "", DEMO_TASK_TRACKER_SPEC)
    await repo.upsert_project("webhook-ingestion-service", "Webhook Ingestion Service", "", DEMO_WEBHOOK_SPEC)

    if spec_file is not None:
        text = spec_file.read_text(encoding="utf-8")
        await repo.upsert_project(project_slug, project_slug, "Custom PR spec", text)

    return repo


async def run_pr_audit(
    diff_text: str,
    project_slug: str = "payment-idempotency-api",
    spec_file: Path | None = None,
) -> AuditReport:
    """Run SpecAuditStateGraph against a PR diff in-memory."""
    spec_repo = await _build_seeded_repo(spec_file=spec_file, project_slug=project_slug)
    sess_repo = InMemorySessionRepository()
    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=sess_repo)
    report, _ = await graph.run_once(project_slug=project_slug, code_or_task=diff_text)
    return report


async def post_github_pr_comment(
    repo_full_name: str,
    pr_number: int,
    token: str,
    body: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Create or update the SpecForge PR Bot comment on a GitHub Pull Request."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    base_url = f"https://api.github.com/repos/{repo_full_name}"
    async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
        list_resp = await client.get(f"{base_url}/issues/{pr_number}/comments", headers=headers)
        list_resp.raise_for_status()
        existing_id: int | None = None
        for comment in list_resp.json():
            if isinstance(comment, dict) and PR_COMMENT_MARKER in str(comment.get("body", "")):
                existing_id = int(comment["id"])
                break

        if existing_id is not None:
            patch_resp = await client.patch(
                f"{base_url}/issues/comments/{existing_id}",
                headers=headers,
                json={"body": body},
            )
            patch_resp.raise_for_status()
            return "updated"

        post_resp = await client.post(
            f"{base_url}/issues/{pr_number}/comments",
            headers=headers,
            json={"body": body},
        )
        post_resp.raise_for_status()
        return "created"


def _read_git_diff(base_ref: str) -> str:
    proc = subprocess.run(
        ["git", "diff", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed: {proc.stderr.strip()}")
    return proc.stdout


def should_fail_exit(report: AuditReport, fail_on_fail: bool = False, fail_on_clarification: bool = False) -> bool:
    """Return True when the PR bot should exit 1 for the given audit report."""
    if report.telemetry.fallback_used and report.telemetry.model_used == "deterministic-mock":
        return False
    has_blocker = any(v.severity == "BLOCKER" for v in report.violations)
    if fail_on_clarification:
        return report.status in ("NEEDS_CLARIFICATION", "WARN", "FAIL") or has_blocker
    if fail_on_fail:
        return report.status == "FAIL"
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SpecForge AI GitHub PR Audit Bot")
    parser.add_argument("--project", default="payment-idempotency-api", help="Target specification slug")
    parser.add_argument("--spec-file", type=Path, default=None, help="Optional Markdown spec file to index")
    parser.add_argument("--diff-file", type=Path, default=None, help="Path to unified diff file")
    parser.add_argument("--base-ref", default="HEAD~1", help="Git base ref when --diff-file is omitted")
    parser.add_argument("--output", type=Path, default=None, help="Optional path to write Markdown comment")
    parser.add_argument("--post-github", action="store_true", help="Post comment to GitHub PR via env vars")
    parser.add_argument("--fail-on-fail", action="store_true", help="Exit 1 if audit status is FAIL")
    parser.add_argument(
        "--fail-on-clarification",
        action="store_true",
        help="Exit 1 if audit status is NEEDS_CLARIFICATION, WARN, FAIL, or has a BLOCKER violation",
    )
    parser.add_argument(
        "--include-path",
        action="append",
        default=[],
        help="Path prefix/substring to include from unified git diff (repeatable)",
    )
    parser.add_argument(
        "--exclude-path",
        action="append",
        default=[],
        help="Path substring to exclude from unified git diff (repeatable)",
    )
    args = parser.parse_args(argv)

    if args.diff_file is not None:
        diff_text = args.diff_file.read_text(encoding="utf-8", errors="replace")
    else:
        diff_text = _read_git_diff(args.base_ref)

    diff_text = filter_unified_diff(
        diff_text,
        include_paths=args.include_path,
        exclude_paths=args.exclude_path,
    )

    if not diff_text.strip():
        print("SpecForge PR Bot: no matching source changes in diff, skipping audit.")
        return 0

    report = asyncio.run(
        run_pr_audit(diff_text=diff_text, project_slug=args.project, spec_file=args.spec_file)
    )
    markdown = format_pr_markdown(report, project_slug=args.project)

    if args.output is not None:
        args.output.write_text(markdown, encoding="utf-8")

    print(markdown)

    if args.post_github:
        token = os.getenv("GITHUB_TOKEN", "")
        repo_name = os.getenv("GITHUB_REPOSITORY", "")
        pr_num_raw = os.getenv("PR_NUMBER", "")
        if not token or not repo_name or not pr_num_raw:
            print("Missing GITHUB_TOKEN, GITHUB_REPOSITORY, or PR_NUMBER for --post-github", file=sys.stderr)
            return 2
        action = asyncio.run(
            post_github_pr_comment(
                repo_full_name=repo_name,
                pr_number=int(pr_num_raw),
                token=token,
                body=markdown,
            )
        )
        print(f"SpecForge PR Bot: {action} PR comment on {repo_name}#{pr_num_raw}")

    if should_fail_exit(
        report,
        fail_on_fail=args.fail_on_fail,
        fail_on_clarification=args.fail_on_clarification,
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
