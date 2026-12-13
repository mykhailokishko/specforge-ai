---
name: spec-audit
description: Audit a FastAPI endpoint or code diff against a Markdown technical specification using SpecForge AI rules.
---

# Spec-Driven Audit Workflow

1. Retrieve relevant specification clauses using Hybrid Search (semantic + keyword).
2. If no clause meets the relevance threshold (`0.72`), report `not_in_spec=true` rather than guessing.
3. Check for:
   - Missing authentication / authorization (`exp`, `aud`, `owner_id`).
   - Race conditions / missing idempotency locks (`SELECT FOR UPDATE` or unique constraint).
   - SQL injection, SSRF, floating-point money arithmetic, or unbounded queries.
   - Leaked secrets (ensure secret scrubber ran prior to LLM submission).
4. Emit a structured `AuditReport` with `[BLOCKER]`, `[WARNING]`, `[SUGGESTION]`, minimal patch diff, and pytest regression tests.
