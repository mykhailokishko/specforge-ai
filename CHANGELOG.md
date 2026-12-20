# Changelog

All notable changes to **SpecForge AI** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Session History Graph (`ad80b2e`)**: Added auth-less navigable session graph and `GET /api/v1/audits/{session_id}` session restore endpoint.
- **Separate unification branches (not yet merged here)**:
  - `feat/cli-session-restore` (`61337cd`): Added `Client.GetSession` and `specforge session <session-id> [--json]` in Go CLI.
  - `feat/mcp-backend-mode` (`f03fa83`): Added optional `SPECFORGE_API_URL` backend proxy mode for MCP (`list_spec_projects`, `register_spec`, `audit_code_snippet`, `audit_local_file`, `ask_audit_followup`).

### Changed
- **Gemini Interactions API & `gemini-4-hydrogen` (`backend/app/services/llm_client.py`, `core/config.py`, `.env.example`)**:
  - Migrated `_call_gemini_structured` and `follow_up_chat` from `client.models.generate_content` to `client.interactions.create` (`google-genai >= 3.x`) using `response_format` JSON schema and `interaction.output_text` / `interaction.usage.total_tokens`.
  - Updated default models from deprecated `gemini-2.5-flash` / `gemini-2.5-flash-lite` to `gemini-4-hydrogen` (primary) and `gemini-3.5-flash-lite` (fallback).

### Fixed
- **PR Bot Mock Fallback & Test Name Sanitization (`backend/app/pr_bot.py`, `llm_client.py`)**:
  - Labeled degraded mock-fallback PR comments as `WARN (Mock Fallback)` and returned exit `0` in `should_fail_exit` when `fallback_used=True` with `deterministic-mock`, preventing false-positive CI blocks during Gemini outages.
  - Sanitized generated mock `pytest` function names with `re.sub(r'[^a-z0-9]+', '_', ...)` so rules containing `&` (e.g. `Payment Idempotency & Locking`) emit valid Python identifiers.
- **Resilience & Secret Scrubbing (`b79dbbb`)**: Added TTL expiration on fallback cache entries, provider cooldown short-circuiting, structured fallback logging, and `AQ.` API key redaction.
- **Docker Env & Follow-Up Chat Fallback UX (`a951969`)**: Loaded `.env` in `docker-compose.yml` and improved mock follow-up chat guidance for vague and spec-specific questions.

## [1.0.0] - 2026-12-20

### Added
- **Enhanced `specforge` Go CLI (`go-services/cmd/specforge`, `internal/client`)**:
  - Added `specforge projects` to list indexed specifications and `specforge chat <session-id> --message "..."` for terminal follow-up Q&A with local secret scrubbing.
  - Added `--diff-base <ref>` (audit `git diff <ref>...HEAD`), `--json`, and `--fail-on clarification` output/exit modes to `specforge audit`.
  - Handled structured `event: error` SSE frames in `client.StreamAudit` and `SpecAuditStateGraph.run_once`.
- **`NEEDS_CLARIFICATION` Parity Across CLI, TUI, PR Bot & Frontend**:
  - Rendered `Clarifying Questions` sections in Markdown/plain-text PR formatters (`backend/app/pr_bot.py`, `frontend/src/utils/prFormatter.ts`), Go CLI Markdown/text output, and Bubble Tea TUI (`infoStyle` badge via `statusBadgeStyle`).
  - Added `--fail-on-clarification` parity (`should_fail_exit`) to `backend/app/pr_bot.py`, matching the Go CLI's `--fail-on clarification` exit semantics.
  - Cleared `clarifying_questions` when `not_in_spec=True` in `finalize_pass_report`.
- **UX-Friendly `Makefile` Commands**:
  - Added self-documenting `make` (`help`) menu plus `doctor`, `projects`, `tui`, `demo-buggy`, `demo-clean`, `demo-clarify`, `demo-md`, `demo-json`, `pr-check`, and `pr-check-strict`.
  - Updated `README.md` with real-world usage scenarios, command/output matrix, and expected audit statuses.
- **GitHub PR Audit Bot (`backend/app/pr_bot.py`, `.github/workflows/pr-audit.yml`)**:
  - Added `python -m app.pr_bot` CLI to audit `git diff` or `--diff-file` against built-in or custom `--spec-file` specifications.
  - Added idempotent GitHub PR comment creation/updating via `<!-- specforge-pr-bot -->` marker and `--fail-on-fail` CI gate.
  - Added `.github/workflows/pr-audit.yml` workflow for automated pull request compliance reviews.
- **Enhanced FastMCP Server (`backend/app/mcp_server.py`)**:
  - Seeded all 4 demo specifications (`payment-idempotency-api`, `jwt-auth-middleware`, `task-tracker-api`, `webhook-ingestion-service`).
  - Added `list_spec_projects`, `register_spec`, `audit_local_file` (with workspace path-traversal guard), and `ask_audit_followup` (with secret scrubbing and session history).
- **1-Line CLI Flags, TUI UX & Web UI Quick-Start (`go-services/cmd/specforge`, `internal/tui`, `frontend/src`)**:
  - Added `-c/--code`, `--stdin`, `--spec-file`, `--format text|json|md`, `-o/--output`, `-q/--quiet`, `--no-scrub`, `--fail-on`, `--min-score`, `-a/--ask`, and `--timeout` flags to `specforge audit`.
  - Added `[d]` demo snippet cycling and `[?]`/`[h]` shortcuts/cheatsheet panel in Bubble Tea TUI.
  - Added `DeveloperHelpModal`, inline **One-Line Integration** bar, **Підтримка** `mailto:` button, pinned mobile footer, and author/repo links in Web UI.
- **Deterministic AI System Configuration (`backend/app/services/llm_client.py`)**:
  - Added dedicated `AUDIT_SYSTEM_INSTRUCTION` and `CHAT_SYSTEM_INSTRUCTION` with evidence grounding, scoring rubric, `not_in_spec` guard, `temperature=0.0`, and empty-response validation.

### Fixed
- **Bubble Tea TUI Chat Input & Badge Test (`go-services/internal/tui/model.go`, `model_test.go`)**: Fixed `tea.KeySpace` handling and UTF-8 rune Backspace in follow-up chat mode, and extracted `statusBadgeStyle` so non-TTY badge tests verify styles deterministically.
- **PR Bot Diff Path Filtering (`backend/app/pr_bot.py`, `.github/workflows/pr-audit.yml`)**: Added `filter_unified_diff()` with `--include-path` and `--exclude-path` flags (`backend/app/` included; `tests/`, `evals/`, `demo_data/` excluded) to prevent false positives on test/demo fixtures.
- **PostgreSQL Hybrid RAG Thresholds (`backend/app/repositories/spec_repo.py`, `core/config.py`)**: Tuned `similarity_threshold=0.55` and `fts_rank > 0.01` so CLI/TUI code audits match spec rules reliably.

## [0.2.0] - 2026-12-13

### Added
- **Multi-Domain Demo Specifications (`backend/app/services/seed.py`, `llm_client.py`)**:
  - Added `task-tracker-api` (RBAC ownership, status transition validation, bounded SQL) and `webhook-ingestion-service` (HMAC-SHA256 verification, replay protection, SSRF allowlist, event deduplication) alongside `payment-idempotency-api` and `jwt-auth-middleware`.
- **Interactive Demo Scenarios (`frontend/src/data/demoPresets.ts`, `SpecPanel.tsx`)**:
  - Added 5 one-click demo scenario presets (`Buggy Payment + Secret`, `Compliant Payment`, `JWT & IDOR Flaw`, `Task Tracker API`, `Out-of-Spec Guard`) that auto-select the matching specification and sample code.

### Fixed
- **State Graph Steps 3 & 4 (`backend/app/agent/graph.py`, `tools.py`, `session_repo.py`)**:
  - Replaced the no-op Step 3 (`GeneratePatchAndTests`) with real `tool_synthesize_patch_and_tests()` synthesis and timing.
  - Step 4 (`FinalizePassReport`) now emits its own `trace_span`, enforces report invariants (`not_in_spec`, `BLOCKER -> FAIL`, `WARN`/`PASS` consistency), and persists `final_report_json` to `audit_sessions`.
  - Updated `AgentTracePanel.tsx` to display Step 3 as `3. No Fixes Needed` when skipped on clean/out-of-spec audits.
- **Hybrid RAG & Out-of-Spec Guard (`backend/app/repositories/spec_repo.py`)**:
  - Removed the threshold-bypassing `fallback_sql` in `PostgresSpecRepository.hybrid_search` so unrelated inputs cleanly return `0` chunks and trigger `not_in_spec=True` instead of false-positive violations.
  - Added `snake_case` sub-token splitting (`_extract_domain_words`) and tuned FTS/similarity thresholds (`100%` Recall and `100%` Precision across all 14 eval cases).
- **SSE Resilience & Layout (`graph.py`, `client.ts`, `config.py`, `SpecPanel.tsx`)**:
  - Added SSE `: keepalive` heartbeats, structured `event: error` propagation, and increased `gemini_timeout_sec` to `25.0s` with detailed error context.
  - Stretched the `SpecPanel` code editor vertically to match the right column height and anchored bottom controls.
- **Follow-Up Chat History (`audits.py`, `llm_client.py`)**:
  - Passed persisted conversation history (`ctx.history`) into `follow_up_chat`.

### Security
- **Prompt Injection Hardening (`llm_client.py`)**: Wrapped untrusted code, submissions, and follow-up questions in `<untrusted_*>` delimiters with explicit instruction-isolation rules.
- **Secret Scrubber Expansion (`scrubber.py`, `audits.py`)**: Added backend scrubbing on follow-up chat messages and expanded regex coverage for GitHub tokens, Slack tokens, PEM private keys, and JSON/YAML `:` secrets.
- **Input Bounds, Cache & Error Hygiene (`schemas.py`, `llm_client.py`, `audits.py`, `main.go`)**: Added `max_length` limits on request schemas, bounded `AuditResponseCache` with LRU eviction (`max_size=512`), removed raw internal exception details from API responses, and made Go Gateway CORS configurable via `GATEWAY_CORS_ORIGIN`.

## [0.1.0] - 2026-12-13

### Added
- **Go Edge Gateway & Terminal TUI/CLI (`go-services/`)**:
  - Edge reverse proxy (`cmd/gateway`) with zero-buffer SSE streaming (`FlushInterval: -1`), per-IP token-bucket rate limiting, and JSON secret scrubbing.
  - Terminal CLI & full-screen Bubble Tea TUI (`cmd/specforge`) with `tui`, `audit --ci`, `index`, and `doctor` commands plus client-side pre-flight secret scrubbing.
- **Python FastAPI AI Backend (`backend/`)**:
  - Explicit async State Graph (`RetrieveSpec -> AuditCodeDiff -> [Conditional Edge] -> GeneratePatchAndTests | FinalizePassReport`) with PostgreSQL JSONB checkpointing and follow-up chat.
  - Hybrid RAG (`pgvector` HNSW + `tsvector` GIN with Reciprocal Rank Fusion and relevance threshold gating).
  - Gemini API (`google-genai` SDK) resilience layer: sliding-window RPM rate limiter, exponential backoff, model fallback (`gemini-2.5-flash` -> `gemini-2.5-flash-lite` -> deterministic mock), batch `gemini-embedding-001`, and single-flight SHA-256 cache.
  - FastMCP server (`app/mcp_server.py`) exposing `search_spec_rules` and `audit_code_snippet`.
- **14-Case Edge-Case Evals (`evals/`)**:
  - Covers security (JWT, IDOR, SQLi, SSRF, leaked keys), concurrency (idempotency locks), validation/scale, false-positive controls, and hallucination guard.
- **React + TypeScript Web UI (`frontend/`)**:
  - Split-screen workspace with 1-click Demo FinTech Spec & Buggy Code, live State Graph execution view, expandable Agent Trace, Telemetry Badge, GitHub PR Review Markdown export, and Follow-up Chat.
- **CI/CD & DevOps**:
  - GitHub Actions CI (`ci.yml`) and CD (`cd.yml`) pipelines, `docker-compose.yml`, `Makefile`, `CLAUDE.md`, and `.claude/skills/spec-audit/SKILL.md`.
