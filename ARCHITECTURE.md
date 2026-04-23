# Architecture Reference

## System Architecture

```
                            ┌──────────────────────────────┐
                            │        CloudFront (CDN)       │
                            │   app.example.com             │
                            │   admin.example.com           │
                            │   + WAF (rate limit, OWASP)   │
                            └──────────┬───────────────┬───┘
                                       │               │
                          ┌────────────▼──┐   ┌───────▼────────────┐
                          │   S3 Bucket   │   │   AWS ALB           │
                          │  (React SPA)  │   │  (HTTP:80 → HTTPS) │
                          │  frontend/    │   │  Cognito JWT verify │
                          │  admin/       │   └──────────┬──────────┘
                          └───────────────┘              │
                                              ┌───────────▼──────────────────────────────┐
                                              │           ECS Cluster (Fargate)           │
                                              │                                           │
                                              │  ┌──────┐ ┌───────┐ ┌──────┐ ┌───────┐ │
                                              │  │ auth │ │profile│ │conte-│ │comment│ │
                                              │  │ 8001 │ │ 8002  │ │ nt   │ │ 8004  │ │
                                              │  └──────┘ └───────┘ │ 8003 │ └───────┘ │
                                              │                      └──────┘           │
                                              │  ┌──────┐ ┌───────┐ ┌──────┐ ┌───────┐ │
                                              │  │ like │ │newsfed│ │searc-│ │notif. │ │
                                              │  │ 8005 │ │ 8006  │ │ h    │ │ 8008  │ │
                                              │  └──────┘ └───────┘ │ 8007 │ └──┬────┘ │
                                              │                      └──────┘    │ WS   │
                                              │  ┌─────────────────────────────┐ │      │
                                              │  │    analytics   8009         │ │      │
                                              │  └─────────────────────────────┘ │      │
                                              └────────────────────────┬──────────┘      │
                                                                        │                │
                    ┌───────────────────────────────────────────────────┼────────────────┘
                    │                                                   │
        ┌───────────▼────────────────┐              ┌──────────────────▼───────────────┐
        │     Aurora PostgreSQL      │              │           Amazon SQS              │
        │     Serverless v2          │              │                                   │
        │  social_db                 │              │  newsfeed-queue                   │
        │  ├─ users                  │              │  search-queue                     │
        │  ├─ profiles               │              │  notification-queue               │
        │  ├─ follows                │              │  analytics-queue                  │
        │  ├─ posts                  │              │  erasure-queue                    │
        │  ├─ reactions              │              │  (each with DLQ)                  │
        │  └─ comments               │              └──────────────────────────────────┘
        │  analytics schema:         │
        │  ├─ events                 │              ┌──────────────────────────────────┐
        │  ├─ daily_metrics          │              │        DynamoDB (on-demand)       │
        │  └─ centrality_scores      │              │  socialplatform-{env}-likes       │
        └────────────────────────────┘              │  socialplatform-{env}-newsfeed    │
                                                    │  socialplatform-{env}-notif...    │
        ┌────────────────────────────┐              └──────────────────────────────────┘
        │  ElastiCache Redis         │
        │  cache.t4g.micro           │              ┌──────────────────────────────────┐
        │  ├─ feed:{user_id}         │              │      OpenSearch (prod only)       │
        │  ├─ likes:{post_id}        │              │  t3.small.search                  │
        │  ├─ ws:online              │              │  posts-index                      │
        │  └─ counter:{event_type}   │              │  users-index                      │
        └────────────────────────────┘              │  hashtags-index                   │
                                                    └──────────────────────────────────┘
        ┌────────────────────────────┐
        │      S3 Media Bucket       │              ┌──────────────────────────────────┐
        │  uploads/{user_id}/...     │              │       Cognito User Pool           │
        │  90-day IA transition      │              │  Google OIDC federation           │
        └────────────────────────────┘              │  Microsoft OIDC federation        │
                                                    │  username + password              │
        ┌────────────────────────────┐              └──────────────────────────────────┘
        │   Lambda scheduled jobs    │
        │  nightly-aggregation       │
        │  centrality (weekly)       │
        │  erasure (SQS-triggered)   │
        └────────────────────────────┘
```

## Data Flow: Creating a Post

```
Client
  │  POST /api/v1/posts  (JWT in Authorization header)
  ▼
CloudFront → ALB
  │  ALB validates JWT with Cognito
  ▼
Content Service (ECS)
  │  Persist to Aurora posts table
  │  Return 201 Created
  │
  ├── SQS.send → newsfeed-queue
  ├── SQS.send → search-queue
  └── SQS.send → analytics-queue
         │
         ├── Newsfeed Service (consumer)
         │     DynamoDB.putItem → newsfeed table (fan-out-on-write)
         │     Redis.del → feed:{author_id} (invalidate cache)
         │
         ├── Search Service (consumer)
         │     OpenSearch.index → posts-index
         │
         └── Analytics Service (consumer)
               Aurora.insert → analytics.events
               Redis.incr → counter:post.created
```

## Data Flow: Real-time Notification

```
Like Service
  │  DynamoDB.putItem → likes table
  │  Redis.incr → likes:{post_id}
  │  SQS.send → notification-queue { post_id, liker_id }
  ▼
Notification Service (SQS consumer)
  │  Redis.get → ws:online (is target user connected?)
  │
  ├── [User online]  WebSocket.send → client browser
  └── [User offline] SNS.publish → FCM (mobile push)
```

## Event Envelope Format

All SQS messages share a common envelope:

```json
{
  "event_type": "post.created",
  "producer_service": "content",
  "timestamp": "2024-01-15T10:30:00Z",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000",
  "payload": {
    "post_id": "abc123",
    "author_id": "user456",
    "post_type": "text"
  }
}
```

## CloudFormation Stack Dependency Graph

```
01-network  (VPC, subnets, security groups)
     │
     ├── 02-auth  (Cognito — needs VPC security groups)
     │
     ├── 03-data  (Aurora, DynamoDB, ElastiCache, S3 — needs subnets, SGs)
     │      │
     │      └── 07-lambdas  (needs DB secret ARN from 03-data)
     │
     ├── 04-messaging  (SQS queues — standalone)
     │
     ├── 05-compute  (ECS, ALB — needs subnets, SGs, Cognito, messaging)
     │
     └── 06-cdn  (CloudFront — needs ALB DNS, S3 buckets from 03-data)
```

## Scaling Triggers

| Metric | Threshold | Action |
|---|---|---|
| ECS CPU > 60% | 3 consecutive minutes | Scale out +1 task |
| ECS CPU < 20% | 15 consecutive minutes | Scale in -1 task |
| DAU > 10k | — | Migrate analytics.events to partitioned table or Redshift |
| Feed fanout bottleneck | P99 > 500ms | Switch to fan-out-on-read for high-follower accounts |
| OpenSearch cost | > $100/mo | Evaluate Typesense migration |
| Single-region | SLA requirement | Add Aurora Global + CloudFront multi-region origins |
