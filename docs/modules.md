# SocialPlatform — Module Documentation

**Version:** 1.0  
**Stack:** React.js (frontend) · FastAPI/Python (backend) · AWS (eu-west-1) · LocalStack (dev)

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Repository Structure](#repository-structure)
3. [Backend Services](#backend-services)
   - [Auth Service](#auth-service)
   - [Profile Service](#profile-service)
   - [Content Service](#content-service)
   - [Comment Service](#comment-service)
   - [Like Service](#like-service)
   - [Newsfeed Service](#newsfeed-service)
   - [Search Service](#search-service)
   - [Notification Service](#notification-service)
   - [Analytics Service](#analytics-service)
4. [Frontend Application](#frontend-application)
   - [Main App](#main-app)
   - [Admin Dashboard](#admin-dashboard)
5. [Infrastructure](#infrastructure)
6. [Shared Libraries](#shared-libraries)
7. [Local Development](#local-development)
8. [Environment Variables](#environment-variables)

---

## System Overview

SocialPlatform is a full-featured social networking application comprising 9 backend microservices and 2 React frontends (main app + admin dashboard). Services communicate via REST (synchronous) and SQS (asynchronous events). Real-time notifications are delivered over WebSocket.

```
User Browser / Mobile
        │
   CloudFront (CDN)
        │
   AWS ALB ──── Cognito JWT validation
        │
   ┌────┴──────────────────────────────┐
   │           ECS Cluster             │
   │  auth  profile  content  comment  │
   │  like  newsfeed search  notif     │
   │  analytics                        │
   └────┬──────────────────────────────┘
        │
   ┌────┴────────────────────────────┐
   │  Aurora PG  DynamoDB  Redis     │
   │  OpenSearch  S3  SQS  SNS       │
   └─────────────────────────────────┘
```

---

## Repository Structure

```
socialplatform/
├── docs/
│   ├── adr/                    # Architecture Decision Records
│   └── modules.md              # This file
├── infra/
│   ├── cloudformation/         # CloudFormation stacks
│   └── localstack/             # LocalStack bootstrap scripts
├── services/
│   ├── auth/                   # Authentication service
│   ├── comment/                # Comment service
│   ├── like/                   # Like service
│   ├── profile/                # User profile service
│   ├── content/                # Post/content service
│   ├── newsfeed/               # Newsfeed aggregation service
│   ├── search/                 # Search service
│   ├── notification/           # Notification + WebSocket service
│   └── analytics/              # Analytics event ingestion + API
├── frontend/                   # Main React application
├── admin/                      # Admin React dashboard
├── shared/                     # Shared Python utilities
└── .github/workflows/          # CI/CD pipelines
```

Each service follows this internal layout:
```
services/{name}/
├── app/
│   ├── main.py                 # FastAPI app factory
│   ├── config.py               # Pydantic Settings
│   ├── database.py             # DB session / connection
│   ├── api/                    # Route handlers
│   ├── models/                 # SQLAlchemy / DynamoDB models
│   ├── schemas/                # Pydantic request/response schemas
│   └── services/               # Business logic layer
├── tests/
├── Dockerfile
├── requirements.txt
└── alembic/                    # DB migrations (Aurora services only)
```

---

## Backend Services

### Auth Service

**Port:** 8001  
**Database:** Aurora PostgreSQL (`social_db.users` table)  
**External:** Amazon Cognito User Pool  

Handles user registration, login (username/password), OAuth2 federation (Google, Microsoft), token refresh, and account deletion (GDPR erasure trigger).

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Register with username/password |
| POST | `/api/v1/auth/login` | Login, returns JWT |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| POST | `/api/v1/auth/logout` | Invalidate refresh token |
| DELETE | `/api/v1/auth/account` | GDPR: delete account + publish erasure event |
| GET | `/api/v1/auth/oauth/google` | Redirect to Google OIDC |
| GET | `/api/v1/auth/oauth/microsoft` | Redirect to Microsoft OIDC |

**Events published:** `account.deleted` → `erasure-queue`

---

### Profile Service

**Port:** 8002  
**Database:** Aurora PostgreSQL (`social_db.profiles`, `social_db.follows`)  

Manages user profiles, bio, location, education/work details, privacy settings, and the follow/unfollow social graph.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/profiles/{user_id}` | Get public profile |
| PATCH | `/api/v1/profiles/me` | Update own profile |
| POST | `/api/v1/profiles/{user_id}/follow` | Follow a user |
| DELETE | `/api/v1/profiles/{user_id}/follow` | Unfollow |
| GET | `/api/v1/profiles/me/followers` | List followers |
| GET | `/api/v1/profiles/me/following` | List following |
| PATCH | `/api/v1/profiles/me/privacy` | Update privacy settings |

**Events published:** `user.updated` → `search-queue`, `analytics-queue`  
`user.followed` → `notification-queue`, `analytics-queue`

**Privacy model:** Each profile field has a visibility setting: `public | followers | only_me`. Enforced in the service layer before returning data.

---

### Content Service

**Port:** 8003  
**Database:** Aurora PostgreSQL (`social_db.posts`, `social_db.media`)  
**Storage:** Amazon S3 (media bucket) + AWS MediaConvert (video transcoding)  

Handles creation and management of all post types: text, photo, video, event, and poll. Issues S3 presigned URLs for direct client uploads. Triggers MediaConvert for video transcoding after upload.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/posts` | Create post (any type) |
| GET | `/api/v1/posts/{post_id}` | Get post |
| PATCH | `/api/v1/posts/{post_id}` | Edit post |
| DELETE | `/api/v1/posts/{post_id}` | Delete post |
| GET | `/api/v1/posts/{post_id}/reactions` | List reactions |
| POST | `/api/v1/posts/{post_id}/share` | Share to external platform |
| POST | `/api/v1/media/presign` | Get S3 presigned upload URL |

**Events published:** `post.created`, `post.updated`, `post.deleted` → `newsfeed-queue`, `search-queue`, `analytics-queue`

**Post types:**
- `text` — plain text with optional mentions/hashtags
- `photo` — up to 10 images, S3 presigned upload
- `video` — single video, MediaConvert transcodes to HLS
- `event` — title, date/time, location, RSVP list
- `poll` — question + up to 5 options, expiry date

---

### Comment Service

**Port:** 8004  
**Database:** Aurora PostgreSQL (`social_db.comments`)  

Manages threaded comments on posts, including replies, emoji reactions to comments, and tagging.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/posts/{post_id}/comments` | List comments (paginated) |
| POST | `/api/v1/posts/{post_id}/comments` | Add comment |
| PATCH | `/api/v1/comments/{comment_id}` | Edit comment |
| DELETE | `/api/v1/comments/{comment_id}` | Delete comment |
| POST | `/api/v1/comments/{comment_id}/react` | React with emoji |

**Events published:** `comment.created` → `notification-queue`, `analytics-queue`

---

### Like Service

**Port:** 8005  
**Database:** DynamoDB (`likes` table)  
**Cache:** Redis (like counts)  

High-throughput like/unlike operations. Counts stored in Redis for instant reads; DynamoDB as source of truth.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/posts/{post_id}/like` | Like a post |
| DELETE | `/api/v1/posts/{post_id}/like` | Unlike |
| GET | `/api/v1/posts/{post_id}/likes/count` | Get like count |
| GET | `/api/v1/posts/{post_id}/likes/me` | Did I like this? |

**Events published:** `post.liked` → `notification-queue`, `analytics-queue`

---

### Newsfeed Service

**Port:** 8006  
**Database:** DynamoDB (`newsfeed` table)  
**Cache:** Redis (hot feed cache, 5-minute TTL)  

Consumes post creation events and builds personalised feeds. Uses a fan-out-on-write model for users with <1000 followers; fan-out-on-read for high-follower accounts (celebrity problem mitigation).

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/feed` | Get personalised newsfeed (paginated, cursor-based) |
| POST | `/api/v1/feed/preferences` | Update feed preferences (algorithmic vs chronological) |

**Events consumed:** `post.created` from `newsfeed-queue`

---

### Search Service

**Port:** 8007  
**Backend:** AWS OpenSearch (`t3.small.search`) | PostgreSQL ILIKE (LocalStack fallback)  

Indexes users, posts, and hashtags. Supports fuzzy matching, type filtering, and date-range filtering.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/search` | `?q=&type=users\|posts\|hashtags&page=` |
| GET | `/api/v1/search/trending` | Trending hashtags |

**Events consumed:** `post.created`, `post.updated`, `user.updated` from `search-queue`

---

### Notification Service

**Port:** 8008  
**Database:** DynamoDB (`notifications` table, TTL 90 days)  
**Real-time:** WebSocket (ALB) + Redis (connection registry) + SNS (mobile push fallback)  

Receives notification events from SQS, delivers via open WebSocket, falls back to SNS → FCM for offline users.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/notifications` | List notifications (paginated) |
| PATCH | `/api/v1/notifications/{id}/read` | Mark as read |
| PATCH | `/api/v1/notifications/read-all` | Mark all as read |
| GET | `/api/v1/notifications/preferences` | Get push preferences |
| PATCH | `/api/v1/notifications/preferences` | Update push preferences |
| WS | `/ws` | WebSocket endpoint (`?token=<jwt>`) |

**Events consumed:** `post.liked`, `comment.created`, `user.followed`, `post.shared` from `notification-queue`

---

### Analytics Service

**Port:** 8009  
**Database:** Aurora PostgreSQL (`analytics` schema)  
**Cache:** Redis (real-time counters)  

Ingests all platform events, pre-aggregates metrics nightly, and exposes a read API for the admin dashboard.

**Key endpoints:**

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/analytics/overview` | DAU, MAU, total users/posts |
| GET | `/api/v1/analytics/engagement` | Engagement rate over time |
| GET | `/api/v1/analytics/growth` | Follower growth, new user signups |
| GET | `/api/v1/analytics/retention` | D1/D7/D30 cohort retention |
| GET | `/api/v1/analytics/content` | Top posts by engagement |
| GET | `/api/v1/analytics/centrality` | Social graph centrality scores |

All endpoints require `Authorization: Bearer <admin-jwt>` with `cognito:groups` containing `admin`.

**Events consumed:** All events from `analytics-queue`

---

## Frontend Application

**Tech:** React 18, React Router v6, Zustand (state), React Query (server state), Recharts, Tailwind CSS  
**Build:** Vite  
**Deploy:** S3 + CloudFront  

### Pages

| Route | Component | Description |
|---|---|---|
| `/` | `FeedPage` | Personalised newsfeed |
| `/login` | `LoginPage` | Login / register / OAuth |
| `/profile/:userId` | `ProfilePage` | User profile |
| `/profile/edit` | `EditProfilePage` | Edit own profile |
| `/post/:postId` | `PostDetailPage` | Post + comments |
| `/create` | `CreatePostPage` | Create any post type |
| `/search` | `SearchPage` | Search users/posts/hashtags |
| `/notifications` | `NotificationsPage` | Notification centre |
| `/settings/privacy` | `PrivacySettingsPage` | Privacy controls |

### Key Components

- `PostCard` — renders any post type with reactions, share, comment count
- `CommentThread` — threaded comment display with reply support
- `NotificationBell` — WebSocket-connected real-time indicator
- `MediaUploader` — handles S3 presigned URL upload flow
- `PrivacySelector` — granular per-field visibility control

---

## Admin Dashboard

**Tech:** React 18, Recharts, Tailwind CSS, React Query  
**Deploy:** Separate S3 bucket + CloudFront distribution at `admin.example.com`  
**Access:** Cognito `admin` group membership required  

### Dashboard Pages

| Route | Description | Charts |
|---|---|---|
| `/` | Overview | DAU/MAU sparklines, total users/posts counters |
| `/engagement` | Engagement rate | Line chart (likes+comments/impressions), heatmap by hour |
| `/growth` | Follower & user growth | Area chart, cohort table |
| `/retention` | Audience retention | D1/D7/D30 cohort retention curve |
| `/content` | Content performance | Bar chart top posts, post type breakdown pie |
| `/centrality` | Social graph | Degree centrality ranked table, betweenness bar chart |

---

## Infrastructure

See `infra/cloudformation/` for all stacks:

| Stack | File | Description |
|---|---|---|
| Network | `01-network.yaml` | VPC, subnets, NAT, security groups, VPC endpoints |
| Auth | `02-auth.yaml` | Cognito User Pool, identity providers |
| Data | `03-data.yaml` | Aurora Serverless v2, DynamoDB tables, ElastiCache, S3 |
| Messaging | `04-messaging.yaml` | SQS queues + DLQs, SNS topics |
| Compute | `05-compute.yaml` | ECS cluster, ALB, per-service task definitions |
| CDN | `06-cdn.yaml` | CloudFront distributions, WAF ACL |

Deploy order: 01 → 02 → 03 → 04 → 05 → 06

---

## Shared Libraries

`shared/` contains Python packages installed in every service:

- `shared/event_publisher.py` — SQS event publishing with common envelope
- `shared/middleware.py` — FastAPI middleware: request ID, logging, CORS
- `shared/auth.py` — JWT decode + Cognito JWKS verification
- `shared/config.py` — Base Pydantic Settings with LocalStack switching
- `shared/exceptions.py` — Common HTTP exception classes

---

## Local Development

### Prerequisites

- Docker + Docker Compose
- AWS CLI v2
- Python 3.11+
- Node.js 20+

### Start LocalStack + all services

```bash
# Start LocalStack
docker compose -f docker-compose.localstack.yml up -d

# Bootstrap LocalStack resources (queues, buckets, tables)
python infra/localstack/bootstrap.py

# Start all services
docker compose up

# Or start a single service
docker compose up auth
```

### Run tests

```bash
cd services/auth
USE_LOCALSTACK=true pytest tests/ -v
```

### Frontend dev

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173

cd admin
npm install
npm run dev   # http://localhost:5174
```

---

## Environment Variables

All services share a base set. Service-specific vars are documented in each service's `README.md`.

| Variable | Description | LocalStack value |
|---|---|---|
| `USE_LOCALSTACK` | Enable LocalStack endpoints | `true` |
| `AWS_ENDPOINT_URL` | LocalStack URL | `http://localhost:4566` |
| `AWS_REGION` | AWS region | `eu-west-1` |
| `DATABASE_URL` | Aurora connection string | `postgresql+asyncpg://...` |
| `REDIS_URL` | ElastiCache URL | `redis://localhost:6379` |
| `COGNITO_USER_POOL_ID` | Cognito pool ID | `us-east-1_localstack` |
| `COGNITO_CLIENT_ID` | Cognito app client | from LocalStack |
| `S3_BUCKET_MEDIA` | Media S3 bucket name | `socialplatform-media-local` |
| `SEARCH_BACKEND` | `opensearch` or `postgres` | `postgres` |
| `ENVIRONMENT` | `dev`, `staging`, `prod` | `dev` |
