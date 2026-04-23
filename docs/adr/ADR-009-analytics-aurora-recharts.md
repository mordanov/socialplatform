# ADR-009: Analytics — Aurora PostgreSQL + Recharts Dashboard

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

An admin analytics dashboard is required covering: DAU/MAU statistics, engagement rate, follower growth, audience retention, and social graph centrality. The system must store event data and serve aggregated queries to a React dashboard without a separate data warehouse at pilot scale.

## Decision

- **Event storage:** Separate `analytics` schema inside the existing Aurora PostgreSQL cluster — no additional database cost at pilot scale.
- **Event ingestion:** Analytics service consumes `analytics-queue` (SQS) and writes raw events to `analytics.events` table.
- **Aggregation:** Nightly scheduled Lambda (EventBridge cron) pre-aggregates metrics into `analytics.daily_metrics` table. Real-time metrics served from Redis counters.
- **Dashboard:** React admin app at `admin.example.com` using **Recharts** for all charts.
- **Centrality:** Social graph centrality (degree, betweenness approximation) computed weekly via NetworkX in a Python Lambda from the follower edges in Aurora.

## Metrics Covered

| Metric | Source | Refresh |
|---|---|---|
| DAU / MAU | analytics.events (login events) | Nightly |
| Total posts / comments / likes | analytics.events | Real-time (Redis) |
| Engagement rate | likes+comments / impressions | Nightly |
| Follower growth | follower edge inserts | Nightly |
| Audience retention (D1/D7/D30) | Cohort query on analytics.events | Nightly |
| Top content by engagement | posts + reactions join | Nightly |
| Centrality (degree) | follower graph in Aurora | Weekly |

## Alternatives Considered

| Option | Verdict | Why not |
|---|---|---|
| Amazon Redshift | ❌ | $180+/mo minimum; massive overkill for <1k DAU |
| AWS Timestream | ❌ | Good for IoT/metrics but poor SQL ergonomics for cohort queries |
| ClickHouse (self-hosted) | ❌ | Best OLAP engine but ECS hosting adds ops burden |
| AWS QuickSight | ❌ | Per-user cost ($18/user/mo); React dashboard gives more control |
| Grafana | ❌ | Requires hosting or Grafana Cloud; adds external dependency |

## Consequences

- Admin dashboard protected by Cognito group membership (`admin` group). ALB rule checks for `cognito:groups` claim.
- Analytics schema migrations managed by Alembic alongside main schema migrations.
- When DAU exceeds ~10k, migrate `analytics.events` to a time-partitioned table or promote to Redshift — this is the defined scaling trigger.
