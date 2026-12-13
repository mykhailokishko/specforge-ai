from __future__ import annotations

import asyncio

from app.core.config import settings
from app.repositories.spec_repo import PostgresSpecRepository

DEMO_PAYMENT_SPEC = """# Payment Idempotency API Specification

## 1. Idempotency & Concurrency Control
Every POST /api/v1/payments request MUST require an `idempotency_key` header or field.
Before charging a card, the handler MUST acquire a row-level lock (`SELECT FOR UPDATE`) or enforce a
database unique constraint on `idempotency_key` so concurrent duplicate requests never double-charge.

## 2. Monetary Precision & Validation
All monetary amounts MUST use `Decimal` or integer minor units (`cents`). Never use `float` for money.
Amounts MUST be strictly positive (`amount > 0`).

## 3. SQL Safety & Pagination
All database SELECT/INSERT queries MUST use parameterized SQL. Never interpolate user input via f-strings.
List and SELECT endpoints MUST enforce a `LIMIT` clause (max 100 rows).

## 4. Security & Secrets
Hardcoded API keys or credentials are strictly forbidden.
Webhook URLs MUST validate against an SSRF allowlist and block private/loopback IPs.
"""

DEMO_AUTH_SPEC = """# JWT Auth Middleware Specification

## 1. Token Validation
All protected routes MUST validate JWT `exp` (expiration) and `aud` (audience) claims.
Never set `verify_exp=False`.

## 2. Authorization & Ownership (IDOR)
Every resource fetch or mutation MUST verify `resource.owner_id == current_user.id`.
"""

DEMO_TASK_TRACKER_SPEC = """# Task Tracker API Specification

## 1. Workspace & Ownership Authorization (RBAC / IDOR)
Every task read, update, or delete endpoint MUST verify `task.owner_id == current_user.id` or workspace membership.

## 2. Status Transitions & Input Validation
Task `status` MUST be validated against allowed enum values (`todo`, `in_progress`, `done`).
Task `title` MUST be non-empty and bounded (<= 200 chars).

## 3. Bounded Queries & SQL Safety
All task list queries MUST use parameterized SQL and enforce a `LIMIT` clause (max 100 rows).
"""

DEMO_WEBHOOK_SPEC = """# Webhook Ingestion Service Specification

## 1. Cryptographic Signature & Replay Protection
Every incoming webhook handler MUST verify the `hmac` signature header using constant-time comparison (`hmac.compare_digest`).
Requests MUST validate the `timestamp` header to reject replay attacks older than 5 minutes.

## 2. Outbound Callback SSRF & Deduplication
Outbound webhook relays MUST validate target URLs against an `allowlist` and block private/loopback IPs.
Processed event IDs MUST be deduplicated via `idempotency_key` before side effects.
"""


async def seed_demo_projects(repo: PostgresSpecRepository | None = None) -> None:
    target = repo or PostgresSpecRepository()
    use_remote = bool(settings.gemini_api_key and settings.llm_provider == "gemini")
    await target.upsert_project(
        slug="payment-idempotency-api",
        name="Payment Idempotency API",
        description="FinTech payment gateway spec covering idempotency locks, Decimal precision, SQL safety, and SSRF.",
        spec_text=DEMO_PAYMENT_SPEC,
        allow_remote_embed=use_remote,
    )
    await target.upsert_project(
        slug="jwt-auth-middleware",
        name="JWT Auth Middleware",
        description="Authentication & authorization spec covering JWT exp/aud checks and IDOR ownership rules.",
        spec_text=DEMO_AUTH_SPEC,
        allow_remote_embed=use_remote,
    )
    await target.upsert_project(
        slug="task-tracker-api",
        name="Task Tracker API",
        description="Task management spec covering RBAC ownership, status transition validation, and bounded SQL.",
        spec_text=DEMO_TASK_TRACKER_SPEC,
        allow_remote_embed=use_remote,
    )
    await target.upsert_project(
        slug="webhook-ingestion-service",
        name="Webhook Ingestion Service",
        description="Event ingestion spec covering HMAC signatures, replay protection, SSRF allowlists, and deduplication.",
        spec_text=DEMO_WEBHOOK_SPEC,
        allow_remote_embed=use_remote,
    )


if __name__ == "__main__":
    asyncio.run(seed_demo_projects())
