# SocialPlatform

A full-featured social networking platform built with React.js + FastAPI on AWS.

## Quick Start (Local Development)

Everything runs in Docker — no local Python or Node installs required beyond Docker itself.

### Prerequisites
- Docker + Docker Compose
- Python 3.11+ (only for `bootstrap.py` and `seed_users.py` — needs `boto3` and `httpx`)

```bash
pip install boto3 httpx
```

### 1. Start infrastructure (LocalStack, Postgres, Redis, Cognito)

```bash
docker compose -f docker-compose.localstack.yml up -d localstack cognito-local postgres redis

# Wait ~10 s for LocalStack to be ready, then create AWS resources:
python infra/localstack/bootstrap.py
# → Writes COGNITO_USER_POOL_ID and COGNITO_CLIENT_ID into .env.local
```

### 2. Start all backend services + gateway + frontend

```bash
docker compose -f docker-compose.localstack.yml up -d
```

All services start together:

| URL | What it is |
|---|---|
| http://localhost:8000 | API gateway (nginx) — single entry point for all APIs |
| http://localhost:5173 | Frontend (Vite dev server, hot-reload) |
| http://localhost:5174 | Admin dashboard (Vite dev server, hot-reload) |

Individual service ports (8001–8009) are also exposed for direct debugging.

### 3. Seed test users (first run only)

```bash
python infra/localstack/seed_users.py
```

This creates two accounts you can log in with immediately:

| Email | Password | Role |
|---|---|---|
| user@example.com | Test1234! | Regular user |
| admin@example.com | Admin1234! | Admin (access to dashboard at :5174) |

### 4. Verify everything is up

```bash
curl http://localhost:8000/health            # gateway → auth service
curl http://localhost:8000/api/v1/auth/health
```

### Rebuilding after code changes

```bash
# Rebuild a single service (e.g. content):
docker compose -f docker-compose.localstack.yml up -d --build content

# Rebuild everything:
docker compose -f docker-compose.localstack.yml up -d --build
```

### Resetting local state

```bash
# Wipe all data (Postgres, DynamoDB, Cognito users) and start fresh:
docker compose -f docker-compose.localstack.yml down -v
docker compose -f docker-compose.localstack.yml up -d localstack cognito-local postgres redis
python infra/localstack/bootstrap.py
docker compose -f docker-compose.localstack.yml up -d
python infra/localstack/seed_users.py
```

## Services

| Service | Port | Description |
|---|---|---|
| gateway | 8000 | nginx API gateway — routes all `/api/v1/*` and `/ws` |
| auth | 8001 | Authentication (Cognito wrapper) |
| profile | 8002 | User profiles + follow graph |
| content | 8003 | Posts + media |
| comment | 8004 | Threaded comments |
| like | 8005 | Likes (DynamoDB + Redis) |
| newsfeed | 8006 | Personalised feed |
| search | 8007 | Full-text search |
| notification | 8008 | WebSocket + push notifications |
| analytics | 8009 | Analytics ingestion + API |
| frontend | 5173 | React frontend (Vite) |
| admin | 5174 | Admin dashboard (Vite) |

## Architecture

See [docs/modules.md](docs/modules.md) for full module documentation.  
See [docs/adr/](docs/adr/) for all Architecture Decision Records.

## Deploy to AWS

```bash
# 1. Deploy CloudFormation stacks (in order)
for stack in 01 02 03 04 05 06; do
  aws cloudformation deploy \
    --template-file infra/cloudformation/${stack}-*.yaml \
    --stack-name socialplatform-staging-${stack} \
    --parameter-overrides Environment=staging \
    --capabilities CAPABILITY_NAMED_IAM
done

# 2. Push images to ECR and deploy via GitHub Actions
git push origin main
```

## Running Tests

```bash
# Backend (per service)
cd services/auth
USE_LOCALSTACK=true pytest tests/ -v

# Frontend
cd frontend && npm test
cd admin && npm test
```

## Environment Variables

Copy `.env.example` to `.env.local` and fill in values.  
LocalStack values are pre-populated. Real AWS values set in GitHub Secrets.

## GDPR

Account deletion (`DELETE /api/v1/auth/account`) triggers:
1. Soft delete in Aurora PostgreSQL
2. Cognito user deletion
3. `account.deleted` event → `erasure-queue`
4. Background Lambda deletes DynamoDB items and S3 media for that user

## ADRs

| ADR | Decision |
|---|---|
| [001](docs/adr/ADR-001-deployment-environment.md) | AWS eu-west-1 + LocalStack |
| [002](docs/adr/ADR-002-compute-ecs-fargate.md) | ECS Fargate |
| [003](docs/adr/ADR-003-authentication-cognito.md) | Cognito + Google/Microsoft OIDC |
| [004](docs/adr/ADR-004-database-strategy.md) | Aurora + DynamoDB + ElastiCache |
| [005](docs/adr/ADR-005-api-style-rest-websocket.md) | REST + WebSocket |
| [006](docs/adr/ADR-006-search-opensearch.md) | OpenSearch / Postgres fallback |
| [007](docs/adr/ADR-007-messaging-sqs-websocket.md) | SQS queues + WebSocket fan-out |
| [008](docs/adr/ADR-008-cicd-github-actions.md) | GitHub Actions + ECR + ECS |
| [009](docs/adr/ADR-009-analytics-aurora-recharts.md) | Aurora analytics schema + Recharts |
