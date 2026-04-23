# ADR-002: Compute — ECS Fargate

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

We need a compute platform for 9 Python microservices. The solo developer constraint makes operational overhead a primary concern. The system starts at <1k DAU with a clear path to scale.

## Decision

Use **Amazon ECS Fargate** with all services in a **single ECS cluster**. Tasks start at 0.25 vCPU / 512 MB. Auto-scaling policy on CPU >60% adds tasks up to a configurable max.

## Sizing for <1k DAU

| Service | vCPU | Memory | Min tasks | Max tasks |
|---|---|---|---|---|
| auth | 0.25 | 512 MB | 1 | 3 |
| content | 0.5 | 1 GB | 1 | 4 |
| newsfeed | 0.25 | 512 MB | 1 | 3 |
| all others | 0.25 | 512 MB | 1 | 2 |

## Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| ECS Fargate | No servers, scales to zero-ish, AWS-native | Slightly higher per-task cost than EC2 | ✅ Chosen |
| EC2 Auto Scaling | Cheaper at sustained load | Server patching, capacity planning | ❌ |
| Lambda | Zero infra, per-request billing | Cold start latency unacceptable for sync APIs | ❌ |
| EKS | Best multi-team DX, rich ecosystem | $0.10/hr control plane + steep learning curve for solo dev | ❌ |
| App Runner | Simplest | No VPC private networking without workarounds | ❌ |

## Consequences

- One ECS cluster named `socialplatform-{env}` shared across all services reduces cost.
- Each service has its own ECS Service, Task Definition, IAM Task Role, and Target Group.
- CloudFormation nested stacks: one per service, all referencing a shared `network.yaml` export.
- Fargate Spot used for non-critical services (analytics, search indexer) to cut cost ~70%.
