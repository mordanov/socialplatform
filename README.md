# SocialPlatform

A full-featured social networking platform built with React.js + FastAPI on AWS.

## Quick Start (Local Development)

### Prerequisites
- Docker + Docker Compose
- Python 3.11+
- Node.js 20+
- AWS CLI v2

### 1. Start LocalStack + infrastructure
```bash
docker compose -f docker-compose.localstack.yml up -d

# Wait ~10s for LocalStack to be ready, then bootstrap resources:
python infra/localstack/bootstrap.py
```

### 2. Start all services
```bash
docker compose up
```

### 3. Start frontend
```bash
cd frontend && npm install && npm run dev
# → http://localhost:5173

cd admin && npm install && npm run dev
# → http://localhost:5174 (admin dashboard)
```

## Services

| Service | Port | Description |
|---|---|---|
| auth | 8001 | Authentication (Cognito wrapper) |
| profile | 8002 | User profiles + follow graph |
| content | 8003 | Posts + media |
| comment | 8004 | Threaded comments |
| like | 8005 | Likes (DynamoDB + Redis) |
| newsfeed | 8006 | Personalised feed |
| search | 8007 | Full-text search |
| notification | 8008 | WebSocket + push notifications |
| analytics | 8009 | Analytics ingestion + API |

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
