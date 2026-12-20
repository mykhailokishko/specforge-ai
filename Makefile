.DEFAULT_GOAL := help
.PHONY: help up down logs cli tui doctor projects seed \
	demo-buggy demo-clean demo-clarify demo-md demo-json \
	pr-check pr-check-strict mcp test load-test lint eval

BASE_REF ?= main
PROJECT ?= payment-idempotency-api

help: ## Show this menu of easy commands
	@echo "SpecForge AI — Easy Commands"
	@echo ""
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  make %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo ""
	@echo "Tip: Web UI runs at http://localhost:5173 after 'make up'."
	@echo "Tip: Override PR target with e.g. 'make pr-check PROJECT=jwt-auth-middleware BASE_REF=HEAD~1'."

# ── Stack & Health ───────────────────────────────────────────────────────────
up: ## Start full stack (Postgres + Backend + Go Gateway + Web UI at :5173)
	docker compose up --build -d

down: ## Stop stack and remove database volumes
	docker compose down -v

logs: ## Follow live Docker logs
	docker compose logs -f

doctor: bin/specforge ## Check if Gateway/Backend/DB are healthy
	./bin/specforge doctor

projects: bin/specforge ## List all indexed specifications
	./bin/specforge projects

seed: ## Seed demo specifications into PostgreSQL
	cd backend && uv run python -m app.services.seed

# ── Interactive Interfaces ───────────────────────────────────────────────────
cli: ## Build the Go CLI/TUI binary at ./bin/specforge
	cd go-services && go build -o ../bin/specforge ./cmd/specforge

bin/specforge:
	$(MAKE) cli

tui: bin/specforge ## Open interactive terminal UI ([d] demo, [c] chat, [?] help, [q] quit)
	./bin/specforge tui

mcp: ## Run FastMCP server for Claude Code / IDE integration (stdio)
	cd backend && uv run python -m app.mcp_server

# ── Quick Demo Audits (different output formats) ─────────────────────────────
demo-buggy: bin/specforge ## Audit buggy payment code (text format, expect FAIL)
	./bin/specforge audit -p payment-idempotency-api --spec-file demo_data/payment_spec.md -f demo_data/buggy_payment.py -q

demo-clean: bin/specforge ## Audit clean payment code (text format, expect PASS)
	./bin/specforge audit -p payment-idempotency-api --spec-file demo_data/payment_spec.md -f demo_data/clean_payment.py -q

demo-clarify: bin/specforge ## Audit a vague idea (expect NEEDS_CLARIFICATION + questions)
	./bin/specforge audit -p task-tracker-api -c "Add a user profile endpoint with avatar upload and history" -q

demo-md: bin/specforge ## Audit buggy auth code and save Markdown report to report.md
	./bin/specforge audit -p jwt-auth-middleware --spec-file demo_data/auth_spec.md -f demo_data/buggy_auth.py --format md -o report.md -q
	@echo "Saved Markdown report to ./report.md"

demo-json: bin/specforge ## Audit buggy payment code in JSON format (for scripts/CI)
	./bin/specforge audit -p payment-idempotency-api --spec-file demo_data/payment_spec.md -f demo_data/buggy_payment.py --json -q

# ── Real Git Diff / PR Checks ────────────────────────────────────────────────
pr-check: ## Audit your git diff against $(BASE_REF) and print PR Markdown comment
	cd backend && uv run python -m app.pr_bot \
		--project $(PROJECT) \
		--base-ref $(BASE_REF) \
		--include-path backend/app/ \
		--exclude-path tests/ \
		--exclude-path evals/ \
		--exclude-path demo_data/

pr-check-strict: ## Same as pr-check, but exit 1 on NEEDS_CLARIFICATION/WARN/FAIL/BLOCKER
	cd backend && uv run python -m app.pr_bot \
		--project $(PROJECT) \
		--base-ref $(BASE_REF) \
		--include-path backend/app/ \
		--exclude-path tests/ \
		--exclude-path evals/ \
		--exclude-path demo_data/ \
		--fail-on-clarification

# ── Tests, Lint & Evals ──────────────────────────────────────────────────────
test: ## Run Go, backend pytest, and frontend tests
	cd go-services && go test -race -v ./...
	cd backend && uv run pytest -v
	cd frontend && npm test

load-test: ## Run concurrency & rate-limiter load tests
	cd go-services && go test -race -v -run TestRateLimiterConcurrency ./internal/ratelimit/...
	cd backend && uv run pytest -v tests/test_api_load.py tests/test_rate_limiter_and_fallback.py

lint: ## Run go vet, ruff check, and TypeScript typecheck
	cd go-services && go vet ./...
	cd backend && uv run ruff check .
	cd frontend && npx tsc --noEmit

eval: ## Run the evaluation suite against sample cases
	cd backend && uv run python ../evals/run_evals.py
