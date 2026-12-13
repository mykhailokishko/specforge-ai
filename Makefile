.PHONY: up down logs cli test load-test lint eval mcp seed

up:
	docker compose up --build -d

down:
	docker compose down -v

logs:
	docker compose logs -f

cli:
	cd go-services && go build -o ../bin/specforge ./cmd/specforge

test:
	cd go-services && go test -race -v ./...
	cd backend && uv run pytest -v
	cd frontend && npm test

load-test:
	cd go-services && go test -race -v -run TestRateLimiterConcurrency ./internal/ratelimit/...
	cd backend && uv run pytest -v tests/test_api_load.py tests/test_rate_limiter_and_fallback.py

lint:
	cd go-services && go vet ./...
	cd backend && uv run ruff check .
	cd frontend && npx tsc --noEmit

eval:
	cd backend && uv run python ../evals/run_evals.py

mcp:
	cd backend && uv run python -m app.mcp_server

seed:
	cd backend && uv run python -m app.services.seed
