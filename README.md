# SpecForge AI

**Spec-Driven Development (SDD) Compliance Auditor & Copilot** built with **Go** (Edge Security Gateway + Bubble Tea TUI/CLI), **Python FastAPI** (Explicit State Graph + Hybrid RAG + Gemini API), **PostgreSQL (`pgvector`)**, and **React + TypeScript**.

## What It Does

SpecForge AI audits **your code, git diffs, or feature plans** strictly against **selected Markdown specifications** (rather than acting as an unconstrained code generator):

1. **Match Spec (`RetrieveSpec`)**: Searches specification rules using Hybrid RAG (`pgvector` HNSW + PostgreSQL `tsvector` GIN with RRF). Unrelated inputs return `Out of Spec` (`WARN`) instead of hallucinated violations.
2. **Analyze Code (`AuditCodeDiff`)**: Scrubs secrets (`API_KEY`, JWTs, PEM keys, GitHub/Slack tokens) and audits the submission against matched rules using Gemini (`2.5-flash` -> `2.5-flash-lite` -> deterministic mock).
3. **Suggest Fixes (`GeneratePatchAndTests`)**: Synthesizes patch diffs and `pytest` regression tests when violations are found (or displays `No Fixes Needed` when clean).
4. **Finalize Report (`FinalizePassReport`)**: Enforces report invariants, emits the final `trace_span`, persists `final_report_json` + checkpoints in PostgreSQL, and enables **Checkpoint Follow-Up Chat** with conversation history.

## Architecture

```mermaid
flowchart LR
    TUI["Go CLI / Bubble Tea TUI\n(specforge tui | audit --ci)"] -->|SSE + HTTP| GW
    UI["React + TS Web UI (:5173)"] -->|SSE + HTTP| GW
    Claude["Claude Code / Desktop"] -->|MCP stdio| MCP["FastMCP Server"]
    GW["Go API Gateway (:8080)\nSecret Scrubber + Token Bucket + SSE Proxy"] --> API["FastAPI Backend (:8000)"]
    MCP --> Graph
    API --> Graph["Explicit State Graph\nRetrieve -> Audit -> [Cond] -> Patch/Finalize"]
    Graph --> RL["Gemini Rate Limiter & LRU SHA-256 Cache\n(2.5-flash -> 2.5-flash-lite -> mock)"]
    Graph --> DB[("PostgreSQL 16\npgvector HNSW + tsvector GIN")]
```

## Quick Start

```bash
cp .env.example .env
docker compose up --build -d
```

- **Web UI:** `http://localhost:5173` (routes through Go Gateway `:8080`)
  - Includes **4 pre-seeded specifications** (`payment-idempotency-api`, `jwt-auth-middleware`, `task-tracker-api`, `webhook-ingestion-service`) and **5 Quick Demo Scenarios** (`FAIL`, `PASS`, `WARN` Out-of-Spec Guard).
- **Go CLI & TUI:**
  ```bash
  make cli
  ./bin/specforge doctor
  ./bin/specforge tui
  ./bin/specforge audit --ci --project payment-idempotency-api --file evals/sample_buggy.py
  ```

## Testing & Evals

```bash
# Backend unit tests, lint & 14-case eval suite
cd backend && uv run pytest && uv run ruff check app tests && uv run python ../evals/run_evals.py

# Frontend tests & production build
cd frontend && npm test -- --run && npm run build

# Go Gateway & scrubber tests
cd go-services && go test ./...
```

## GitHub PR Audit Bot

Run locally on any diff or enable `.github/workflows/pr-audit.yml` in CI:

```bash
cd backend
uv run python -m app.pr_bot --project payment-idempotency-api --base-ref main --fail-on-fail
```

- Posts or updates a single PR review comment (`<!-- specforge-pr-bot -->`) with compliance score, violations, collapsible patch diff, and generated `pytest` tests.

## Claude Code MCP Configuration

```json
{
  "mcpServers": {
    "specforge-ai": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/specforge-ai/backend", "python", "-m", "app.mcp_server"]
    }
  }
}
```

## Roadmap (Next Feature Branches)

- **CLI**: Extended `specforge` CLI workflows (multi-file diff auditing, local spec validation).
- **GitHub PR Bot**: Automated PR diff compliance reviews using Markdown/plain-text formatters.
- **MCP Server**: Enhanced IDE/agent tools for real-time pre-commit spec verification.
