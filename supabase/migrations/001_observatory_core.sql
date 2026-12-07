-- 001_observatory_core.sql
-- BanglaTau Observatory / Arena core schema (PostgreSQL 16+)
-- Optional cloud layer: benchmark core remains offline (SQLite + DuckDB + local files).

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'observatory_run_status') THEN
        CREATE TYPE observatory_run_status AS ENUM ('verified', 'quarantined');
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Runs: one row per sealed provenance manifest.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS observatory_runs (
    run_id                  TEXT PRIMARY KEY,
    schema_version          TEXT NOT NULL,
    model                   TEXT,
    git_commit              TEXT NOT NULL,
    git_dirty               BOOLEAN NOT NULL DEFAULT FALSE,
    docker_image_digest     TEXT,
    uv_lock_sha256         TEXT NOT NULL,
    sqlite_schema_sha256    TEXT NOT NULL,
    sql_views_sha256        TEXT,
    accel_backend           TEXT NOT NULL DEFAULT 'python',
    provenance_sha256       TEXT NOT NULL UNIQUE,
    status                  observatory_run_status NOT NULL DEFAULT 'verified',
    provenance              JSONB NOT NULL,
    created_at_utc          TIMESTAMPTZ NOT NULL,
    ingested_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT observatory_runs_schema_version_chk
        CHECK (schema_version = 'banglatau.provenance/v1')
);

CREATE INDEX IF NOT EXISTS observatory_runs_status_created_idx
    ON observatory_runs (status, created_at_utc DESC);
CREATE INDEX IF NOT EXISTS observatory_runs_model_idx
    ON observatory_runs (model);

-- ---------------------------------------------------------------------------
-- Episodes: normalized TrajectoryV1 rows (one per task trial).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS observatory_episodes (
    id                      BIGSERIAL PRIMARY KEY,
    run_id                  TEXT NOT NULL REFERENCES observatory_runs(run_id) ON DELETE RESTRICT,
    domain                  TEXT NOT NULL,
    condition               TEXT NOT NULL,
    task_id                 TEXT NOT NULL,
    trial                   INTEGER NOT NULL DEFAULT 0 CHECK (trial >= 0),
    passed                  BOOLEAN,
    cost_usd                NUMERIC(12, 6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
    latency_ms              INTEGER NOT NULL DEFAULT 0 CHECK (latency_ms >= 0),
    cmi_score               NUMERIC(8, 6) NOT NULL DEFAULT 0 CHECK (cmi_score >= 0 AND cmi_score <= 1),
    final_state_sha256      TEXT,
    failure_category        TEXT,
    trajectory              JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (run_id, domain, condition, task_id, trial)
);

CREATE INDEX IF NOT EXISTS observatory_episodes_run_idx
    ON observatory_episodes (run_id);
CREATE INDEX IF NOT EXISTS observatory_episodes_model_domain_condition_idx
    ON observatory_episodes (domain, condition, task_id);
CREATE INDEX IF NOT EXISTS observatory_episodes_passed_idx
    ON observatory_episodes (passed);

-- ---------------------------------------------------------------------------
-- Arena models: Elo / Bradley-Terry rating state.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS arena_models (
    model                   TEXT PRIMARY KEY,
    elo_rating              NUMERIC(10, 4) NOT NULL DEFAULT 1500.0,
    bradley_terry_score     NUMERIC(10, 4) NOT NULL DEFAULT 1500.0,
    matches                 INTEGER NOT NULL DEFAULT 0 CHECK (matches >= 0),
    wins                    INTEGER NOT NULL DEFAULT 0 CHECK (wins >= 0),
    losses                  INTEGER NOT NULL DEFAULT 0 CHECK (losses >= 0),
    ties                    INTEGER NOT NULL DEFAULT 0 CHECK (ties >= 0),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Arena votes: append-only vote record (dedup guard enforced in RPC).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS arena_votes (
    id                      BIGSERIAL PRIMARY KEY,
    model_a                 TEXT NOT NULL REFERENCES arena_models(model) ON DELETE RESTRICT,
    model_b                 TEXT NOT NULL REFERENCES arena_models(model) ON DELETE RESTRICT,
    winner                  TEXT NOT NULL CHECK (winner IN ('a', 'b', 'tie')),
    condition               TEXT NOT NULL CHECK (condition IN ('C0', 'C1', 'C2', 'C3')),
    voter_fingerprint_hash  TEXT NOT NULL,
    model_a_rating_before   NUMERIC(10, 4) NOT NULL,
    model_b_rating_before   NUMERIC(10, 4) NOT NULL,
    model_a_rating_after    NUMERIC(10, 4) NOT NULL,
    model_b_rating_after    NUMERIC(10, 4) NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT arena_votes_distinct_models_chk CHECK (model_a <> model_b)
);

CREATE INDEX IF NOT EXISTS arena_votes_pair_time_idx
    ON arena_votes (model_a, model_b, voter_fingerprint_hash, created_at DESC);
CREATE INDEX IF NOT EXISTS arena_votes_created_idx
    ON arena_votes (created_at DESC);

-- ---------------------------------------------------------------------------
-- Leaderboard snapshots: precomputed rollups for the dashboard.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leaderboard_snapshots (
    id                      BIGSERIAL PRIMARY KEY,
    model                   TEXT NOT NULL,
    domain                  TEXT NOT NULL,
    condition               TEXT NOT NULL,
    n_tasks                 INTEGER NOT NULL DEFAULT 0,
    pass_at_1               NUMERIC(8, 6),
    pass_at_2               NUMERIC(8, 6),
    pass_at_3               NUMERIC(8, 6),
    pass_at_4               NUMERIC(8, 6),
    total_cost_usd          NUMERIC(14, 6) NOT NULL DEFAULT 0,
    cost_per_resolved_usd   NUMERIC(14, 6),
    c0_delta                NUMERIC(8, 6),
    computed_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model, domain, condition)
);

CREATE INDEX IF NOT EXISTS leaderboard_snapshots_model_idx
    ON leaderboard_snapshots (model);
CREATE INDEX IF NOT EXISTS leaderboard_snapshots_condition_idx
    ON leaderboard_snapshots (condition);

-- ---------------------------------------------------------------------------
-- Audit log: append-only.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS observatory_audit_log (
    id                      BIGSERIAL PRIMARY KEY,
    event_type              TEXT NOT NULL,
    run_id                  TEXT,
    actor                   TEXT,
    payload                 JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS observatory_audit_log_run_idx
    ON observatory_audit_log (run_id, created_at DESC);
CREATE INDEX IF NOT EXISTS observatory_audit_log_event_idx
    ON observatory_audit_log (event_type, created_at DESC);

-- ---------------------------------------------------------------------------
-- RLS: public read for verified/leaderboard/arena, writes via service role RPCs.
-- ---------------------------------------------------------------------------
ALTER TABLE observatory_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE observatory_episodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE arena_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE arena_votes ENABLE ROW LEVEL SECURITY;
ALTER TABLE leaderboard_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE observatory_audit_log ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS observatory_runs_public_read ON observatory_runs;
CREATE POLICY observatory_runs_public_read ON observatory_runs
    FOR SELECT USING (status = 'verified');

DROP POLICY IF EXISTS observatory_episodes_public_read ON observatory_episodes;
CREATE POLICY observatory_episodes_public_read ON observatory_episodes
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM observatory_runs r
            WHERE r.run_id = observatory_episodes.run_id AND r.status = 'verified'
        )
    );

DROP POLICY IF EXISTS arena_models_public_read ON arena_models;
CREATE POLICY arena_models_public_read ON arena_models FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS arena_votes_public_read ON arena_votes;
CREATE POLICY arena_votes_public_read ON arena_votes FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS leaderboard_snapshots_public_read ON leaderboard_snapshots;
CREATE POLICY leaderboard_snapshots_public_read ON leaderboard_snapshots FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS observatory_audit_log_public_read ON observatory_audit_log;
CREATE POLICY observatory_audit_log_public_read ON observatory_audit_log FOR SELECT USING (TRUE);

-- No INSERT/UPDATE/DELETE policies for anon/authenticated: only service_role (bypasses RLS)
-- and SECURITY DEFINER RPCs should write.

COMMIT;
