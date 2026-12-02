COMPOSE := podman-compose
S ?= mem0

.PHONY: up down destroy build logs ps smoke reset lock lint format security check

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

destroy:
	@printf 'This deletes data/postgres, data/neo4j and history. Continue? [y/N] ' && read ans && [ "$$ans" = y ]
	$(COMPOSE) down
	rm -rf data/postgres data/neo4j history

build:
	$(COMPOSE) build

logs:
	$(COMPOSE) logs -f $(S)

ps:
	podman ps --filter name=mem0-selfhost --format 'table {{.Names}}\t{{.Status}}'

smoke:
	./scripts/smoke.sh

reset:
	curl -s -X POST http://127.0.0.1:8888/reset

lock:
	uv lock

lint:
	uv sync --only-dev --quiet
	uv run --no-sync ruff check .

format:
	uv run --no-sync ruff format mcp

security:
	uv run --no-sync bandit -c pyproject.toml -r server mcp -q

check: lint security
