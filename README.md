# SpecForge AI

**Spec-Driven Development (SDD) Copilot & Code Audit Agent** built with **Go** (Edge Security Gateway + Bubble Tea TUI/CLI), **Python FastAPI** (Explicit State Graph + Hybrid RAG + Gemini API), **PostgreSQL (`pgvector`)**, and **React + TypeScript**.

## Architecture

```mermaid
flowchart LR
    TUI["Go CLI / Bubble Tea TUI\n(specforge tui | audit --ci)"] -->|SSE + HTTP| GW
    UI["React + TS Web UI (:5173)"] -->|SSE + HTTP| GW
    Claude["Claude Code / Desktop"] -->|MCP stdio| MCP["FastMCP Server"]
    GW["Go API Gateway (:8080)\nSecret Scrubber + Token Bucket + SSE Proxy"] --> API["FastAPI Backend (:8000)"]
    MCP --> Graph
    API --> Graph["Explicit State Graph\nRetrieve -> Audit -> [Cond] -> Patch/Finalize"]
    Graph --> RL["Gemini Rate Limiter & SHA-256 Cache\n(2.5-flash -> 2.5-flash-lite -> mock)"]
    Graph --> DB[("PostgreSQL 16\npgvector HNSW + tsvector GIN")]
```

## Quick Start

```bash
cp .env.example .env
docker compose up --build -d
```

- **Web UI:** `http://localhost:5173` (clicks through Go Gateway `:8080`)
- **Go CLI & TUI:**
  ```bash
  make cli
  ./bin/specforge doctor
  ./bin/specforge tui
  ./bin/specforge audit --ci --project payment-idempotency-api --file evals/sample_buggy.py
  ```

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
