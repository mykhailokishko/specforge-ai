# SpecForge AI — Claude Code Architecture & Workflow Rules

## Separation of Responsibilities
1. **Go (`go-services/`)**: Edge API Gateway (`cmd/gateway`) + Bubble Tea TUI & CI CLI (`cmd/specforge`). Owns secret scrubbing at the edge/client, token-bucket rate limiting, zero-buffer SSE proxying, and git diff extraction.
2. **Python (`backend/app/`)**: Clean Architecture (`api/routes`, `domain`, `repositories`, `services`, `agent`). Never place SQL or LLM calls directly inside FastAPI route handlers.
3. **Frontend (`frontend/src/`)**: Strict TypeScript (zero `any`), React 18+, Tailwind CSS. All requests go through the Go Gateway (`:8080`).

## Verification Commands
- Go: `cd go-services && go vet ./... && go test -race -v ./...`
- Backend: `cd backend && uv run ruff check . && uv run pytest -v`
- Evals: `make eval`
- Frontend: `cd frontend && npx tsc --noEmit && npm test && npm run build`
