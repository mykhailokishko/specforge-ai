# Changelog

All notable changes to **SpecForge AI** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
