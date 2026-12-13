from __future__ import annotations

import re
from dataclasses import dataclass

_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED_AWS_KEY]"),
    ("gemini_api_key", re.compile(r"AIza[0-9A-Za-z\-_]{30,}"), "[REDACTED_GEMINI_KEY]"),
    ("api_key", re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9\-_]{20,}"), "[REDACTED_API_KEY]"),
    ("bearer_token", re.compile(r"(?i)Bearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED_TOKEN]"),
    ("jwt_token", re.compile(r"eyJ[A-Za-z0-9\-_]+\.eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+"), "[REDACTED_JWT]"),
    (
        "db_uri_password",
        re.compile(r"(postgres(?:ql)?|mysql|redis|mongodb)://([^:\s]+):([^@\s]+)@"),
        r"\1://\2:[REDACTED_PASS]@",
    ),
    (
        "env_secret",
        re.compile(
            r"(?i)\b(API_KEY|SECRET_KEY|PASSWORD|PRIVATE_KEY|ACCESS_TOKEN|DB_PASS)"
            r"\s*=\s*[\"']?[^\[\s\"'\n][^\s\"'\n]{5,}[\"']?"
        ),
        r"\1=[REDACTED_SECRET]",
    ),
]


@dataclass(frozen=True)
class ScrubResult:
    text: str
    redactions: int
    matched_rules: list[str]


def scrub_text(text: str) -> ScrubResult:
    if not text:
        return ScrubResult(text="", redactions=0, matched_rules=[])
    out = text
    total = 0
    matched: list[str] = []
    for name, pattern, mask in _RULES:
        found = pattern.findall(out)
        if found:
            total += len(found)
            matched.append(name)
            out = pattern.sub(mask, out)
    return ScrubResult(text=out, redactions=total, matched_rules=matched)
