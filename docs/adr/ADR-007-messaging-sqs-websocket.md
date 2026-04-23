# ADR-007: Messaging — SQS + SNS + WebSocket

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

Two distinct messaging needs:
1. **Async event propagation** between services (e.g. post created → update newsfeed, index for search)
2. **Real-time user notifications** (e.g. someone liked your post → push to browser/mobile instantly)

## Decision

### Async events: Amazon SQS (Standard queues)

One queue per consumer, not per event type:

| Queue | Consumer | Events |
|---|---|---|
| `newsfeed-queue` | Newsfeed service | post.created, post.shared |
| `search-queue` | Search service | post.created, post.updated, user.updated |
| `notification-queue` | Notification service | like, comment, follow, mention |
| `analytics-queue` | Analytics service | all events |
| `erasure-queue` | GDPR Lambda | account.deleted |

Each queue has a Dead Letter Queue (DLQ) with 3 retries.

### Real-time push: WebSocket via Notification service

The Notification service:
1. Consumes `notification-queue`
2. Looks up active WebSocket connections for target user from Redis
3. Pushes JSON payload over open WebSocket
4. Falls back to **AWS SNS → FCM** for mobile push if no active WS connection

## Alternatives Considered

| Option | Verdict | Why not |
|---|---|---|
| Amazon EventBridge | ❌ | Better for cross-account/service choreography; more complex routing rules than needed |
| MSK (Kafka) | ❌ | Overkill for <1k DAU; $200+/mo minimum; replay not needed yet |
| SNS fan-out only | ❌ | No persistence, no DLQ, harder to replay |
| Firebase Cloud Messaging only | ❌ | External dependency; no in-app WS notifications |
| Socket.IO self-hosted | ❌ | Extra ops; ALB natively supports WS |

## Consequences

- Producers call a shared `EventPublisher` utility class that wraps `boto3.client('sqs').send_message()`.
- All events share a common envelope: `{ event_type, payload, producer_service, timestamp, trace_id }`.
- SQS message retention: 4 days. Analytics queue: 14 days.
- Long polling (20s) used by all consumers to minimise cost.
