.DEFAULT_GOAL := help

# A value from the environment or the command line wins over .env, as in compose.
env_value = $(shell sed -n 's/^$(1)=//p' .env 2>/dev/null | tail -1 | sed "s/^[\"']//;s/[\"']$$//")
setting = $(or $($(1)),$(call env_value,$(1)),$(2))

API_URL = http://localhost:$(call setting,RESEARCH_API_PORT,8321)
POSTGRES_URL = postgresql://research:research@localhost:$(call setting,RESEARCH_POSTGRES_PORT,5432)
TEST_DATABASE_URL = $(call setting,RESEARCH_TEST_DATABASE_URL,$(POSTGRES_URL)/research_test)
ARCH = $(call setting,ARCH_COMMAND)
BASE ?= origin/docs/research-platform-plan
PYTEST = uv run --project service pytest
WORKERS ?= 6
# What Playwright installs before the path; CI adds --with-deps.
PLAYWRIGHT_BROWSER ?= chromium
WEB_E2E_PORT = $(shell expr $(call setting,RESEARCH_API_PORT,8321) + 1000)
HEALTH_SECONDS ?= 60
LOG_LINES ?= 100
# The pnpm that web/package.json pins, so none has to be installed first.
PNPM = npx --yes $(shell sed -n 's/.*"packageManager": "\(pnpm@[^"]*\)".*/\1/p' web/package.json)

.PHONY: help setup status build up down logs load sql test postgres-up test-postgres test-live arch arch-check check web-install web-dev web-build web-check web-end-to-end

help: ## List the commands
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

setup: ## Give this worktree its own settings, then show them
	@python3 tools/worktree_settings.py
	@$(MAKE) --no-print-directory status

status: ## Show this checkout's addresses and containers
	@echo "API       $(API_URL)"
	@echo "Postgres  $(POSTGRES_URL)/research"
	@docker compose ps

build: ## Build this checkout's image
	docker compose build

up: build ## Build, start the stack and wait for the API
	docker compose up -d || { docker compose logs --tail $(LOG_LINES); exit 1; }
	@curl -fsS -o /dev/null --max-time 5 --retry $(HEALTH_SECONDS) --retry-delay 1 --retry-all-errors \
		--retry-max-time $(HEALTH_SECONDS) $(API_URL)/api/health 2>/dev/null \
		|| { docker compose logs --tail $(LOG_LINES); echo "$(API_URL)/api/health did not answer in $(HEALTH_SECONDS) s" >&2; exit 1; }
	@echo "up: $(API_URL)"

down: ## Stop the stack and keep the database
	docker compose down

logs: ## Show recent logs (S=<service> for one)
	docker compose logs --tail $(LOG_LINES) $(S)

load: ## Load a company into the running stack (TICKER=NKE)
	@test -n "$(TICKER)" || { echo "usage: make load TICKER=NKE" >&2; exit 2; }
	@python3 tools/load_company.py $(API_URL) $(TICKER)

sql: export QUERY = $(value Q)
sql: ## Run SQL in this checkout's database (Q="select ...")
	@test -n "$$QUERY" || { echo 'usage: make sql Q="select ..."' >&2; exit 2; }
	@docker compose exec -T postgres psql -U research -d research -v ON_ERROR_STOP=1 -c "$$QUERY"

test: ## Run the unit tests (T=<path> narrows)
	$(PYTEST) $(or $(T),service/tests/unit) -n $(WORKERS) -q

postgres-up:
	docker compose up -d --wait postgres

test-postgres: postgres-up ## Run the Postgres tests (T=<path> narrows)
	RESEARCH_TEST_DATABASE_URL="$(TEST_DATABASE_URL)" $(PYTEST) $(or $(T),service/tests/postgres) -m postgres -q

test-live: postgres-up ## Run the tests that call the real SEC, with .env (T=<path> narrows)
	set -a; . ./.env; set +a; \
		RESEARCH_TEST_DATABASE_URL="$(TEST_DATABASE_URL)" $(PYTEST) $(or $(T),service/tests/live) -m live -q

require-arch = test -n '$(ARCH)' || { echo "ARCH_COMMAND is not set; add it to .env (see .env.example)" >&2; exit 2; }

arch: ## Run the architecture command (A="model validate")
	@$(require-arch)
	$(ARCH) $(A)

arch-check: ## Validate the architecture model and check the changes since BASE
	@$(require-arch)
	$(ARCH) model validate
	$(ARCH) check --base $(BASE)

web-install: ## Install the frontend's packages
	$(PNPM) --dir web install --frozen-lockfile

web-dev: ## Serve the frontend with reload, its api being this checkout's stack
	API_URL=$(API_URL) $(PNPM) --dir web dev

web-build: ## Build the frontend into web/dist
	$(PNPM) --dir web build

web-check: ## Lint, type-check and test the frontend, check its API types, build it
	$(PNPM) --dir web lint
	$(PNPM) --dir web typecheck
	$(PNPM) --dir web test
	$(PNPM) --dir web check-api-types
	$(PNPM) --dir web build

web-end-to-end: web-build ## Run the browser path against the built frontend, its api mocked
	$(PNPM) --dir web exec playwright install $(PLAYWRIGHT_BROWSER)
	WEB_E2E_PORT=$(WEB_E2E_PORT) $(PNPM) --dir web e2e

check: test test-postgres web-check web-end-to-end ## Run what CI runs
