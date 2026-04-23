-- Run automatically by Postgres container on first start.
-- Creates the analytics schema so services don't need to race on startup.

CREATE SCHEMA IF NOT EXISTS analytics;

-- Ensure extensions available for full-text search fallback
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
