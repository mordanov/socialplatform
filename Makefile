.PHONY: help up down bootstrap migrate test test-svc lint build deploy-staging

SERVICES := auth profile comment content like newsfeed search notification analytics

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Local dev ────────────────────────────────────────────────────────────────

up: ## Start LocalStack + all services (docker compose)
	docker compose -f docker-compose.localstack.yml up -d
	@echo "Waiting for LocalStack to be ready..."
	@sleep 8
	$(MAKE) bootstrap
	docker compose up

down: ## Stop all containers
	docker compose down
	docker compose -f docker-compose.localstack.yml down

bootstrap: ## Bootstrap LocalStack resources (queues, tables, buckets, cognito)
	AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test \
	AWS_DEFAULT_REGION=eu-west-1 \
	python infra/localstack/bootstrap.py

localstack-only: ## Start only LocalStack + Postgres + Redis (not services)
	docker compose -f docker-compose.localstack.yml up -d
	@echo "LocalStack + Postgres + Redis started"
	@sleep 8
	$(MAKE) bootstrap

# ── Database migrations ───────────────────────────────────────────────────────

migrate: ## Run Alembic migrations for all Aurora services
	@for svc in auth profile content comment analytics; do \
		echo "Migrating $$svc..."; \
		(cd services/$$svc && alembic upgrade head); \
	done

migrate-svc: ## Run migration for one service: make migrate-svc SVC=auth
	cd services/$(SVC) && alembic upgrade head

revision: ## Create new migration: make revision SVC=auth MSG="add column"
	cd services/$(SVC) && alembic revision --autogenerate -m "$(MSG)"

# ── Testing ───────────────────────────────────────────────────────────────────

test: ## Run all backend tests (requires LocalStack running)
	@for svc in $(SERVICES); do \
		echo "\n── Testing $$svc ──"; \
		(cd services/$$svc && \
		USE_LOCALSTACK=true \
		AWS_ENDPOINT_URL=http://localhost:4566 \
		AWS_REGION=eu-west-1 \
		AWS_ACCESS_KEY_ID=test \
		AWS_SECRET_ACCESS_KEY=test \
		DATABASE_URL=postgresql+asyncpg://socialadmin:localdev@localhost:5432/social_db \
		REDIS_URL=redis://localhost:6379 \
		ENVIRONMENT=test \
		SEARCH_BACKEND=postgres \
		pytest tests/ -v --tb=short 2>&1) || true; \
	done

test-svc: ## Test one service: make test-svc SVC=auth
	cd services/$(SVC) && \
	USE_LOCALSTACK=true \
	AWS_ENDPOINT_URL=http://localhost:4566 \
	AWS_REGION=eu-west-1 \
	AWS_ACCESS_KEY_ID=test \
	AWS_SECRET_ACCESS_KEY=test \
	DATABASE_URL=postgresql+asyncpg://socialadmin:localdev@localhost:5432/social_db \
	REDIS_URL=redis://localhost:6379 \
	ENVIRONMENT=test \
	SEARCH_BACKEND=postgres \
	pytest tests/ -v --tb=short

test-frontend: ## Run frontend tests
	cd frontend && npm test

test-admin: ## Run admin dashboard tests
	cd admin && npm test

# ── Linting ───────────────────────────────────────────────────────────────────

lint: ## Lint all Python services with ruff + black
	@for svc in $(SERVICES); do \
		echo "Linting $$svc..."; \
		ruff check services/$$svc/ && black --check services/$$svc/ || true; \
	done

lint-fix: ## Auto-fix lint issues
	@for svc in $(SERVICES); do \
		ruff check --fix services/$$svc/ && black services/$$svc/ || true; \
	done

lint-frontend: ## Lint frontend TypeScript
	cd frontend && npm run lint
	cd admin && npm run lint

# ── Build ─────────────────────────────────────────────────────────────────────

build: ## Build all Docker images
	@for svc in $(SERVICES); do \
		echo "Building $$svc..."; \
		docker build -t socialplatform/$$svc:local services/$$svc/; \
	done

build-svc: ## Build one service: make build-svc SVC=auth
	docker build -t socialplatform/$(SVC):local services/$(SVC)/

build-frontend: ## Build frontend for production
	cd frontend && npm ci && npm run build

build-admin: ## Build admin dashboard for production
	cd admin && npm ci && npm run build

# ── CloudFormation ────────────────────────────────────────────────────────────

cfn-lint: ## Validate all CloudFormation templates
	cfn-lint infra/cloudformation/*.yaml

deploy-infra: ## Deploy all CF stacks to staging (requires AWS credentials)
	@ENV=staging; \
	for stack in 01-network 02-auth 03-data 04-messaging 05-compute 06-cdn; do \
		echo "Deploying $$stack..."; \
		aws cloudformation deploy \
			--template-file infra/cloudformation/$$stack*.yaml \
			--stack-name socialplatform-$$ENV-$$stack \
			--parameter-overrides Environment=$$ENV \
			--capabilities CAPABILITY_NAMED_IAM \
			--no-fail-on-empty-changeset; \
	done

# ── Utilities ─────────────────────────────────────────────────────────────────

logs: ## Tail logs for a service: make logs SVC=auth
	docker compose logs -f $(SVC)

shell: ## Open shell in a service container: make shell SVC=auth
	docker compose exec $(SVC) /bin/bash

psql: ## Open psql shell
	docker compose -f docker-compose.localstack.yml exec postgres \
		psql -U socialadmin -d social_db

redis-cli: ## Open redis-cli
	docker compose -f docker-compose.localstack.yml exec redis redis-cli

clean: ## Remove all __pycache__ and .pyc files
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
