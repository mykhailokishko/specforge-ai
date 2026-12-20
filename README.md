# SpecForge AI

**Spec-Driven Development (SDD) Compliance Auditor & Copilot** built with **Go** (Edge Security Gateway + Bubble Tea TUI/CLI), **Python FastAPI** (Explicit State Graph + Hybrid RAG + Gemini API), **PostgreSQL (`pgvector`)**, and **React + TypeScript**.

[![M8ven Score](https://m8ven.ai/badge/mcp/mykhailokishko/specforge-ai)](https://m8ven.ai/mcp/mykhailokishko/specforge-ai?s=readme)

## What It Does

SpecForge AI audits **your code, git diffs, or feature plans** strictly against **selected Markdown specifications** (rather than acting as an unconstrained code generator):

1. **Match Spec (`RetrieveSpec`)**: Searches specification rules using Hybrid RAG (`pgvector` HNSW + PostgreSQL `tsvector` GIN with RRF). Unrelated inputs return `Out of Spec` (`WARN`) instead of hallucinated violations.
2. **Analyze Code (`AuditCodeDiff`)**: Scrubs secrets (`API_KEY`, `AQ.` keys, JWTs, PEM keys, GitHub/Slack tokens) and audits the submission against matched rules using the Gemini Interactions API (`gemini-4-hydrogen` -> `gemini-3.5-flash-lite` -> deterministic mock).
3. **Suggest Fixes (`GeneratePatchAndTests`)**: Synthesizes patch diffs and `pytest` regression tests when violations are found (or displays `No Fixes Needed` when clean).
4. **Finalize Report (`FinalizePassReport`)**: Enforces report invariants, emits the final `trace_span`, persists `final_report_json` + checkpoints in PostgreSQL, and enables **Checkpoint Follow-Up Chat** with conversation history.

## Architecture

```mermaid
flowchart LR
    TUI["Go CLI / Bubble Tea TUI\n(specforge tui | audit | projects | chat)"] -->|SSE + HTTP| GW
    UI["React + TS Web UI (:5173)"] -->|SSE + HTTP| GW
    Claude["Claude Code / IDE"] -->|MCP stdio| MCP["FastMCP Server\n(6 tools)"]
    PR["GitHub Actions PR Bot\n(app.pr_bot)"] --> Graph
    GW["Go API Gateway (:8080)\nSecret Scrubber + Token Bucket + SSE Proxy"] --> API["FastAPI Backend (:8000)"]
    MCP --> Graph
    API --> Graph["Explicit State Graph\nRetrieve -> Audit -> [Cond] -> Patch/Finalize"]
    Graph --> RL["Gemini Interactions API Limiter & TTL/LRU Cache\n(gemini-4-hydrogen -> gemini-3.5-flash-lite -> mock)"]
    Graph --> DB[("PostgreSQL 16\npgvector HNSW + tsvector GIN")]
```

## Real-World Usage

Use SpecForge AI as a **strict spec-checker** instead of an open-ended chatbot:

- **Before coding (planning):** Submit a rough feature description → get `NEEDS_CLARIFICATION` with targeted questions on missing auth, limits, and edge cases.
- **While coding (CLI / TUI / MCP):** Audit files or snippets locally with automatic pre-flight secret scrubbing.
- **In Pull Requests (GitHub Actions / PR Bot):** Audit only changed source lines in a PR, post one updatable Markdown comment, and optionally fail CI on blockers or unclear specs (`--fail-on clarification` in CLI / `--fail-on-clarification` in PR Bot).
- **Hallucination guard:** Unrelated code or prose returns `WARN` (`Out of Spec`) instead of fabricated violations.

## Quick Start & Easy Commands

```bash
cp .env.example .env
make up        # Start Postgres + Backend + Go Gateway + Web UI (http://localhost:5173)
make           # Print all easy commands
```

| Command | Format / Mode | What to Expect |
| :--- | :--- | :--- |
| `make up` / `make down` / `make logs` | Docker stack | Start, stop (+ wipe volumes), or tail logs |
| `make doctor` / `make projects` | CLI health & list | Verify Gateway/Backend/DB and list indexed specs |
| `make tui` | Bubble Tea TUI | Interactive terminal UI (`[d]` demo, `[c]` chat, `[?]` help, `[q]` quit) |
| `make mcp` | MCP stdio | Run FastMCP server for Claude Code / IDE integration |
| `make demo-buggy` | Plain text | Audit `buggy_payment.py` → **`FAIL`** with violations & fixes |
| `make demo-clean` | Plain text | Audit `clean_payment.py` → **`PASS`** (`100/100`) |
| `make demo-clarify` | Plain text | Audit vague idea → **`NEEDS_CLARIFICATION`** + questions |
| `make demo-md` | Markdown file | Audit `buggy_auth.py` → saves report to `./report.md` |
| `make demo-json` | JSON | Audit `buggy_payment.py` → structured JSON for scripts/CI |
| `make pr-check` | PR Markdown | Diff branch vs `BASE_REF` (default `main`) and print PR comment |
| `make pr-check-strict` | PR CI gate | Same as `pr-check`, exits `1` on `NEEDS_CLARIFICATION`, `WARN`, `FAIL`, or `BLOCKER` |
| `make test` / `make lint` / `make eval` | Quality checks | Run tests, linters (`go vet`, `ruff`, `tsc`), and eval suite |

- **Web UI:** `http://localhost:5173` (routes through Go Gateway `:8080`)
  - Includes **4 pre-seeded specifications** (`payment-idempotency-api`, `jwt-auth-middleware`, `task-tracker-api`, `webhook-ingestion-service`), **5 Quick Demo Scenarios**, an auth-less **Session History Graph** (`GET /api/v1/audits/{session_id}`), an inline **One-Line Integration** bar, **CLI / PR Bot / MCP** help modal, and a **Підтримка** (`mailto:`) button.
- **Direct Go CLI flags (when customizing):**
  ```bash
  make cli
  ./bin/specforge --help
  ./bin/specforge audit -p payment-idempotency-api -c "def pay(amount: float): pass" --ci -a "How to fix?"
  ./bin/specforge audit -p my-api --spec-file ./spec.md -f ./app.py --format md -o report.md -q
  cat app.py | ./bin/specforge audit -p jwt-auth-middleware --stdin --json --min-score 80
  ./bin/specforge audit -p payment-idempotency-api --diff-base main --fail-on clarification
  ./bin/specforge projects --json && ./bin/specforge chat <session-id> -m "Show Decimal fix"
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
uv run python -m app.pr_bot \
  --project payment-idempotency-api \
  --base-ref main \
  --include-path backend/app/ \
  --exclude-path tests/ \
  --exclude-path evals/ \
  --exclude-path demo_data/ \
  --fail-on-clarification # or --fail-on-fail
```

- Audits only source changes (`--include-path` / `--exclude-path`) and posts or updates a single PR review comment (`<!-- specforge-pr-bot -->`) with compliance score, violations, collapsible patch diff, and generated `pytest` tests. When live Gemini falls back to `deterministic-mock`, the comment is labeled `WARN (Mock Fallback)` and exits `0` to avoid false-positive CI blocks.

## Claude Code / IDE MCP Configuration

Available MCP tools in `app.mcp_server`:
- `list_spec_projects` — list all indexed specifications
- `register_spec` — index/update a custom Markdown specification
- `search_spec_rules` — Hybrid RRF search over specification clauses
- `audit_code_snippet` — audit a code snippet or `git diff`
- `audit_local_file` — audit a workspace file (with path-traversal protection)
- `ask_audit_followup` — follow-up Q&A on an audit session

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

## Core Integrations

- **Go CLI & TUI (`go-services/cmd/specforge`)**: `tui`, `audit` (`--file`, `--staged`, `--diff-base`, `--json`, `--ci`), `projects`, `index`, `chat`, `doctor`. Routes through Go Gateway + FastAPI + PostgreSQL (shared backend with Web UI).
- **GitHub PR Bot (`backend/app/pr_bot.py`)**: Automated PR diff compliance reviews via `.github/workflows/pr-audit.yml` with path filtering, idempotent PR comments, and in-memory execution for stateless CI.
- **MCP Server (`backend/app/mcp_server.py`)**: IDE/agent integration with 6 tools (`list_spec_projects`, `register_spec`, `search_spec_rules`, `audit_code_snippet`, `audit_local_file`, `ask_audit_followup`). Currently runs in-process with `InMemory*` repositories on this branch.
- **Pending unification branches (separate):** `feat/cli-session-restore` (`specforge session <id>`) and `feat/mcp-backend-mode` (optional `SPECFORGE_API_URL` HTTP proxy mode for MCP).
