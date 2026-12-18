.PHONY: setup up down test test-backend test-ai test-frontend eval seed smoke logs

setup: ## create .env and install local dev dependencies
	@test -f .env || cp .env.example .env
	cd ai-service && python -m venv .venv && . .venv/bin/activate 2>/dev/null || . .venv/Scripts/activate; pip install -r requirements.txt -r requirements-dev.txt
	cd frontend && pnpm install --frozen-lockfile
	@echo "Edit .env (set ANTHROPIC_API_KEY or an OpenAI-compatible LLM_BASE_URL), then run: make up"

up: ## build and start the whole stack
	@test -f .env || cp .env.example .env
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

test: test-backend test-ai test-frontend ## run all test suites

test-backend: ## needs Docker (Testcontainers) and JDK 21 + Maven, or use the container line in README
	cd backend && mvn -B test

test-ai:
	cd ai-service && python -m pytest -q

test-frontend:
	cd frontend && pnpm test

seed: ## re-create the seed data (wipes the DB volume!)
	docker compose down -v
	docker compose up -d postgres redis backend

smoke: ## end-to-end smoke test against the running stack
	python scripts/smoke_test.py

eval: ## intent/slot/booking/latency evaluation against the running stack
	python eval/run_eval.py
