#!/usr/bin/env bash
set -euo pipefail

COMPOSE="docker-compose -f docker-compose.localstack.yml"

log()  { echo "[start.sh] $*"; }
ok()   { echo "[start.sh] ✓ $*"; }
fail() { echo "[start.sh] ✗ $*" >&2; exit 1; }

wait_for_http() {
    local name="$1" url="$2" retries="${3:-30}"
    log "Waiting for $name ..."
    for i in $(seq 1 $retries); do
        if curl -sf "$url" -o /dev/null 2>/dev/null; then
            ok "$name is up"
            return 0
        fi
        sleep 2
    done
    fail "$name did not become ready after $((retries * 2))s"
}

wait_for_port() {
    local name="$1" host="$2" port="$3" retries=30
    log "Waiting for $name ..."
    for i in $(seq 1 $retries); do
        if nc -z "$host" "$port" 2>/dev/null; then
            ok "$name is up"
            return 0
        fi
        sleep 2
    done
    fail "$name did not become ready after $((retries * 2))s"
}

# ── step 1: clean slate ───────────────────────────────────────────────────────

log "Stopping and removing existing containers ..."
$COMPOSE down -v --remove-orphans || true

# ── step 2: start infrastructure ─────────────────────────────────────────────

log "Starting infrastructure (LocalStack, Cognito, Postgres, Redis) ..."
$COMPOSE up -d localstack cognito-local postgres redis

wait_for_http "LocalStack"  "http://localhost:4566/_localstack/health"
wait_for_port "cognito-local" "localhost" "9229"
wait_for_port "Postgres"      "localhost" "5432"

# ── step 3: bootstrap AWS resources ──────────────────────────────────────────

log "Bootstrapping LocalStack resources ..."
python3 infra/localstack/bootstrap.py
ok "Bootstrap complete — .env.local updated with Cognito IDs"

# ── step 4: build and start all services ─────────────────────────────────────

log "Building and starting all services ..."
$COMPOSE up -d --build

wait_for_http "API gateway"  "http://localhost:8000/health"      60
wait_for_http "Auth service" "http://localhost:8001/health"         60

# ── step 5: seed test users ───────────────────────────────────────────────────

log "Seeding test users ..."
python3 infra/localstack/seed_users.py

# ── done ──────────────────────────────────────────────────────────────────────

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Local environment is ready"
echo ""
echo "  Frontend    http://localhost:5173"
echo "  Admin       http://localhost:5174"
echo "  API gateway http://localhost:8000"
echo ""
echo "  user@example.com  / Test1234!"
echo "  admin@example.com / Admin1234!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
