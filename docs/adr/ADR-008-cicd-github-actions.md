# ADR-008: CI/CD — GitHub Actions + ECR + ECS Rolling Deploy

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

As a solo developer, the CI/CD pipeline must: run fast, require minimal maintenance, and prevent broken code from reaching production. The monorepo layout means we need path-based change detection to avoid rebuilding all 9 services on every commit.

## Decision

**GitHub Actions** with:
- **Path filtering** (`on.push.paths`) — only affected services rebuild.
- **Two workflow files:**
  - `ci.yml` — lint + test on every PR (runs against LocalStack in GitHub Actions service containers)
  - `cd.yml` — build → push to ECR → rolling ECS deploy on merge to `main`
- **Amazon ECR** for container images (private, same AWS account, no cross-registry latency).
- **ECS rolling deployment** (min 50% healthy, max 200%) — zero-downtime for pilot scale.

## Pipeline Stages

```
PR opened
  └─ ci.yml
       ├─ cfn-lint (CloudFormation validation)
       ├─ ruff + black (Python lint/format)
       ├─ pytest (unit + integration, LocalStack as service container)
       └─ eslint + vitest (frontend)

Merge to main
  └─ cd.yml
       ├─ Detect changed services (git diff)
       ├─ docker build + push to ECR (only changed services)
       ├─ aws ecs update-service --force-new-deployment
       └─ wait for service stability (aws ecs wait services-stable)
```

## Environments

| Branch | Environment | Deployment target |
|---|---|---|
| `feature/*` | local only | LocalStack |
| `main` | staging | AWS eu-west-1 staging account |
| `release/*` | prod | AWS eu-west-1 prod account |

## Alternatives Considered

| Option | Verdict | Why not |
|---|---|---|
| AWS CodePipeline | ❌ | More expensive, harder to debug, worse DX than GH Actions |
| GitLab CI | ❌ | No existing GitLab account; migration overhead |
| CircleCI | ❌ | Additional vendor; GH Actions sufficient |
| ArgoCD + GitOps | ❌ | Requires Kubernetes; overkill for ECS solo project |

## Consequences

- OIDC federation between GitHub Actions and AWS — no long-lived AWS credentials stored in GitHub secrets.
- Image tags: `{service}:{git-sha}` — immutable, traceable.
- Rollback: `aws ecs update-service --task-definition {previous-arn}` — one command.
- CloudFormation stack updates run separately via `infra.yml` workflow triggered manually or on `infra/**` changes.
