# ADR-003: Authentication — Amazon Cognito

**Date:** 2024-01-01  
**Status:** Accepted  
**Deciders:** Solo developer

## Context

The system requires three authentication paths:
1. Google OAuth2 (social login)
2. Microsoft OAuth2 (social login)
3. Username + password stored in the system

Additionally, the ALB must be able to verify tokens without hitting the auth service on every request.

## Decision

Use **Amazon Cognito User Pools** for all three auth paths:
- Google and Microsoft configured as **OIDC identity providers** in Cognito.
- Username/password stored natively in Cognito (SRP protocol, bcrypt-equivalent hashing managed by AWS).
- Cognito issues **JWTs (access + id + refresh tokens)**.
- **ALB Cognito Authenticator** validates JWTs at the edge — no auth sidecar needed in each service.
- The Auth microservice wraps Cognito for token refresh, logout, and user provisioning events.

## Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| Cognito | AWS-native, ALB integration, OIDC federation, 50k MAU free | Limited UI customisation | ✅ Chosen |
| Auth0 | Excellent DX, flexible rules | External dependency, cost at scale | ❌ |
| Keycloak (self-hosted) | Full control, open source | Operational burden unacceptable for solo dev | ❌ |
| Custom JWT (FastAPI) | Full control | Security liability — must own token lifecycle, rotation, revocation | ❌ |

## Token Flow

```
Client → Cognito Hosted UI → Google/Microsoft/Password
       ← JWT (access_token, id_token, refresh_token)
Client → ALB → (JWT validated by ALB) → ECS Service
               X-Cognito-Claims header forwarded to service
```

## Consequences

- GDPR: Cognito supports right-to-erasure via `AdminDeleteUser`. A `/account/delete` endpoint calls this.
- Privacy settings stored in User DB (Aurora), not in Cognito attributes.
- Cognito User Pool ARN exported from `auth.yaml` stack, consumed by `compute-*.yaml` stacks.
