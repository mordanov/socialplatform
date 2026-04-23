# ADR-006: Search — AWS OpenSearch

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

The platform requires fast, relevant search across users, posts, and hashtags. The system must support fuzzy matching, relevance scoring, and filtering by post type or date.

## Decision

Use **AWS OpenSearch Service** with a single-node `t3.small.search` domain (sufficient for <1k DAU, ~$25/month).

- The Search microservice handles indexing and query via the `opensearch-py` client.
- Documents indexed: user profiles, posts (text/photo/video/event/poll), hashtags.
- Index updates triggered by SQS events from the content and profile services (eventual consistency, ~1s lag acceptable).
- Search API exposed at `GET /api/v1/search?q=&type=&page=`.

### Index Design

```
users-index:    { user_id, username, bio, location }
posts-index:    { post_id, author_id, type, body, tags, created_at }
hashtags-index: { tag, post_count }
```

## Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| AWS OpenSearch | Managed, AWS-native, Lucene-quality relevance | Cost (~$25/mo for t3.small) | ✅ Chosen |
| PostgreSQL pg_trgm | Zero extra infra, free | Poor relevance scoring, no fuzzy match at scale | ❌ (used as fallback in LocalStack) |
| Algolia | Excellent SaaS DX, zero-ops | External dependency, $29+/mo, data leaves AWS | ❌ |
| Typesense | Open source, fast | Self-hosted on ECS = more ops for solo dev | ❌ |

## LocalStack Note

OpenSearch is not fully supported in LocalStack OSS. In local dev, the Search service falls back to `PostgreSQL ILIKE` queries via a `SEARCH_BACKEND=postgres` env flag. Staging/prod always use OpenSearch.

## Consequences

- Content and Profile services publish `post.created`, `post.updated`, `user.updated` events to SQS.
- Search service consumes those events and re-indexes asynchronously.
- No synchronous search indexing on the write path — this avoids coupling and latency spikes.
