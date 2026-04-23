# ADR-001: Deployment Environment & Local Dev Parity

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

We need a deployment strategy that supports local development with fast feedback loops and cloud deployment to AWS. As a solo developer, operational overhead must be minimised. The system should behave identically locally and in the cloud to avoid environment-specific failures.

## Decision

Use **AWS eu-west-1** as the target cloud with **LocalStack** providing local AWS API parity for development. All AWS SDK calls and CloudFormation stacks are written once and run against both LocalStack (locally) and real AWS (CI/CD + staging/prod).

## Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| LocalStack | Free, offline, fast, AWS API compatible | Not 100% feature parity on all services | ✅ Chosen |
| Docker Compose mocks | Simple setup | Diverges from prod; brittle integration tests | ❌ |
| Real AWS for dev | True parity | Costs money on every dev iteration | ❌ |
| Testcontainers only | Good for DB/cache testing | No CloudFormation/IAM testing | ❌ |

## Consequences

- **Easier:** All infra tested locally before hitting AWS; zero cloud cost during development.
- **Harder:** Some services (OpenSearch, MediaConvert) have limited LocalStack OSS support — mocked in unit tests, tested against real AWS in staging only.
- `USE_LOCALSTACK=true` env flag switches all boto3 endpoint URLs at runtime.
- `docker-compose.localstack.yml` boots SQS, S3, DynamoDB, ElastiCache, Cognito locally.
