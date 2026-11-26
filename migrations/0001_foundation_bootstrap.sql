-- SERVIQ Phase 01.0 Foundation Schema Migration 0001
-- Scope: Non-governance runtime bootstrap and diagnostic state ONLY.
-- Explicitly excludes unresolved Phase 00 crypto, KRL, WORM, and OD-01 erasure schemas.

CREATE TABLE IF NOT EXISTS foundation_runtime_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    service_name TEXT NOT NULL,
    phase TEXT NOT NULL,
    org_id TEXT NOT NULL,
    security_isolation_mode TEXT NOT NULL,
    bootstrapped_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS foundation_health_audit (
    event_id TEXT PRIMARY KEY,
    recorded_at_utc TEXT NOT NULL,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    details_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_foundation_health_audit_recorded_at
    ON foundation_health_audit (recorded_at_utc);
