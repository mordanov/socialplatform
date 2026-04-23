# ADR-004: Database Strategy — Polyglot Persistence

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

Different services have fundamentally different data access patterns. Using one database engine for all services would force us to compromise on either cost, performance, or simplicity.

## Decision

Use three database engines, each chosen for its access pattern:

| Store | Engine | Services | Reason |
|---|---|---|---|
| Relational | Aurora PostgreSQL Serverless v2 | auth, profile, content, comment, analytics | Joins, ACID, GDPR erasure cascades, full-text search via pg_trgm fallback |
| Key-value / document | DynamoDB (on-demand) | like, newsfeed | High write throughput, sub-ms reads, no join complexity, scales to zero cost |
| Cache | ElastiCache Redis (single node, t4g.micro) | All services | Feed hydration, session cache, rate limiting, pub/sub for WS notifications |

### Aurora Serverless v2 Sizing

- Minimum: **0.5 ACU** (~$0.06/hr at idle — near-zero cost for pilot)
- Maximum: **4 ACU** (sufficient for <1k DAU peak)
- Multi-AZ: **disabled in dev**, **enabled in prod** only
- One cluster, three databases: `social_db`, `analytics_db`, `search_db`

### DynamoDB Tables

| Table | PK | SK | Notes |
|---|---|---|---|
| `likes` | `post_id` | `user_id` | GSI on user_id for "liked by me" |
| `newsfeed` | `user_id` | `created_at` | TTL 30 days |
| `notifications` | `user_id` | `created_at` | TTL 90 days |

## Alternatives Considered

| Option | Verdict | Why not |
|---|---|---|
| Single PostgreSQL for everything | ❌ | Like/feed tables would need heavy sharding as scale grows |
| MongoDB | ❌ | Adds operational complexity; Aurora covers document-like needs via JSONB |
| Redis as primary DB | ❌ | No durability guarantee; fine as cache only |
| RDS Multi-AZ (not Aurora) | ❌ | Aurora Serverless v2 costs less at low load and scales better |

## Consequences

- SQLAlchemy async (with asyncpg driver) for Aurora.
- aioboto3 for DynamoDB.
- aioredis for ElastiCache.
- GDPR erasure: CASCADE deletes on `user_id` FK in Aurora; explicit DynamoDB item deletion in a background Lambda triggered by account deletion event on SQS.
