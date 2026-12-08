-- 004_plpgsql_v21_conditions_and_analytics.sql
-- BanglaTau v21.0.0 PL/pgSQL expansion:
--   - Extend Arena condition support from C0..C3 to C0..C24
--   - Add failure_taxonomy_snapshots and cost_pareto_snapshots tables with RLS
--   - Add PL/pgSQL RPCs: recompute_failure_taxonomy, recompute_cost_pareto,
--     unquarantine_run, compare_runs, get_arena_leaderboard
--   - Keep submit_verified_run and quarantine_run synchronized with all rollups

BEGIN;

-- ---------------------------------------------------------------------------
-- 1) Expand arena_votes condition CHECK from C0..C3 to C0..C24 (v21.0.0)
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    v_conname TEXT;
BEGIN
    FOR v_conname IN
        SELECT c.conname
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = 'public'
          AND t.relname = 'arena_votes'
          AND c.contype = 'c'
          AND pg_get_constraintdef(c.oid) ILIKE '%condition%'
    LOOP
        EXECUTE format('ALTER TABLE public.arena_votes DROP CONSTRAINT %I', v_conname);
    END LOOP;
END $$;

ALTER TABLE public.arena_votes
    ADD CONSTRAINT arena_votes_condition_v21_chk
    CHECK (condition ~ '^C([0-9]|1[0-9]|2[0-4])$');

-- Update record_arena_vote to allow C0..C24 while keeping signature & output unchanged.
CREATE OR REPLACE FUNCTION record_arena_vote(
    p_model_a TEXT,
    p_model_b TEXT,
    p_winner TEXT,
    p_condition TEXT,
    p_voter_hash TEXT
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_a TEXT;
    v_b TEXT;
    v_winner TEXT;
    v_condition TEXT;
    v_voter TEXT;
    v_row_a arena_models%ROWTYPE;
    v_row_b arena_models%ROWTYPE;
    v_ra DOUBLE PRECISION;
    v_rb DOUBLE PRECISION;
    v_ea DOUBLE PRECISION;
    v_eb DOUBLE PRECISION;
    v_sa DOUBLE PRECISION;
    v_sb DOUBLE PRECISION;
    v_ka DOUBLE PRECISION;
    v_kb DOUBLE PRECISION;
    v_new_ra DOUBLE PRECISION;
    v_new_rb DOUBLE PRECISION;
    v_recent_exists BOOLEAN;
BEGIN
    v_a := NULLIF(BTRIM(p_model_a), '');
    v_b := NULLIF(BTRIM(p_model_b), '');
    v_winner := LOWER(NULLIF(BTRIM(p_winner), ''));
    v_condition := UPPER(NULLIF(BTRIM(p_condition), ''));
    v_voter := NULLIF(BTRIM(p_voter_hash), '');

    IF v_a IS NULL OR v_b IS NULL THEN
        RAISE EXCEPTION 'model_a and model_b are required' USING ERRCODE = '22023';
    END IF;
    IF v_a = v_b THEN
        RAISE EXCEPTION 'model_a and model_b must differ' USING ERRCODE = '22023';
    END IF;
    IF v_winner NOT IN ('a', 'b', 'tie') THEN
        RAISE EXCEPTION 'winner must be one of: a, b, tie' USING ERRCODE = '22023';
    END IF;
    IF v_condition IS NULL OR v_condition !~ '^C([0-9]|1[0-9]|2[0-4])$' THEN
        RAISE EXCEPTION 'condition must be one of C0..C24' USING ERRCODE = '22023';
    END IF;
    IF v_voter IS NULL THEN
        RAISE EXCEPTION 'voter_fingerprint_hash is required' USING ERRCODE = '22023';
    END IF;

    SELECT EXISTS (
        SELECT 1
        FROM arena_votes av
        WHERE av.voter_fingerprint_hash = v_voter
          AND av.condition = v_condition
          AND LEAST(av.model_a, av.model_b) = LEAST(v_a, v_b)
          AND GREATEST(av.model_a, av.model_b) = GREATEST(v_a, v_b)
          AND av.created_at > NOW() - INTERVAL '60 seconds'
    ) INTO v_recent_exists;

    IF v_recent_exists THEN
        RAISE EXCEPTION 'duplicate vote cooldown active for this voter/pair/condition'
            USING ERRCODE = '22023';
    END IF;

    INSERT INTO arena_models (model) VALUES (v_a) ON CONFLICT (model) DO NOTHING;
    INSERT INTO arena_models (model) VALUES (v_b) ON CONFLICT (model) DO NOTHING;

    -- Deterministic lock order prevents deadlocks across concurrent votes.
    PERFORM 1 FROM arena_models WHERE model IN (v_a, v_b) ORDER BY model FOR UPDATE;

    SELECT * INTO v_row_a FROM arena_models WHERE model = v_a;
    SELECT * INTO v_row_b FROM arena_models WHERE model = v_b;

    v_ra := v_row_a.elo_rating::DOUBLE PRECISION;
    v_rb := v_row_b.elo_rating::DOUBLE PRECISION;
    v_ea := 1.0 / (1.0 + POWER(10.0, (v_rb - v_ra) / 400.0));
    v_eb := 1.0 - v_ea;

    IF v_winner = 'a' THEN
        v_sa := 1.0; v_sb := 0.0;
    ELSIF v_winner = 'b' THEN
        v_sa := 0.0; v_sb := 1.0;
    ELSE
        v_sa := 0.5; v_sb := 0.5;
    END IF;

    v_ka := CASE WHEN v_row_a.matches < 30 THEN 32.0 ELSE 16.0 END;
    v_kb := CASE WHEN v_row_b.matches < 30 THEN 32.0 ELSE 16.0 END;

    v_new_ra := v_ra + v_ka * (v_sa - v_ea);
    v_new_rb := v_rb + v_kb * (v_sb - v_eb);

    UPDATE arena_models
    SET elo_rating = ROUND(v_new_ra::NUMERIC, 4),
        bradley_terry_score = ROUND(v_new_ra::NUMERIC, 4),
        matches = matches + 1,
        wins = wins + CASE WHEN v_winner = 'a' THEN 1 ELSE 0 END,
        losses = losses + CASE WHEN v_winner = 'b' THEN 1 ELSE 0 END,
        ties = ties + CASE WHEN v_winner = 'tie' THEN 1 ELSE 0 END,
        updated_at = NOW()
    WHERE model = v_a;

    UPDATE arena_models
    SET elo_rating = ROUND(v_new_rb::NUMERIC, 4),
        bradley_terry_score = ROUND(v_new_rb::NUMERIC, 4),
        matches = matches + 1,
        wins = wins + CASE WHEN v_winner = 'b' THEN 1 ELSE 0 END,
        losses = losses + CASE WHEN v_winner = 'a' THEN 1 ELSE 0 END,
        ties = ties + CASE WHEN v_winner = 'tie' THEN 1 ELSE 0 END,
        updated_at = NOW()
    WHERE model = v_b;

    INSERT INTO arena_votes (
        model_a, model_b, winner, condition, voter_fingerprint_hash,
        model_a_rating_before, model_b_rating_before,
        model_a_rating_after, model_b_rating_after
    ) VALUES (
        v_a, v_b, v_winner, v_condition, v_voter,
        ROUND(v_ra::NUMERIC, 4), ROUND(v_rb::NUMERIC, 4),
        ROUND(v_new_ra::NUMERIC, 4), ROUND(v_new_rb::NUMERIC, 4)
    );

    INSERT INTO observatory_audit_log (event_type, actor, payload)
    VALUES (
        'arena_vote_recorded',
        v_voter,
        jsonb_build_object(
            'model_a', v_a, 'model_b', v_b, 'winner', v_winner,
            'condition', v_condition,
            'model_a_rating_after', ROUND(v_new_ra::NUMERIC, 4),
            'model_b_rating_after', ROUND(v_new_rb::NUMERIC, 4)
        )
    );

    RETURN jsonb_build_object(
        'ok', TRUE,
        'model_a', jsonb_build_object('model', v_a, 'before', ROUND(v_ra::NUMERIC, 4), 'after', ROUND(v_new_ra::NUMERIC, 4)),
        'model_b', jsonb_build_object('model', v_b, 'before', ROUND(v_rb::NUMERIC, 4), 'after', ROUND(v_new_rb::NUMERIC, 4)),
        'winner', v_winner,
        'condition', v_condition
    );
END;
$$;

-- ---------------------------------------------------------------------------
-- 2) Failure taxonomy & Cost-Pareto snapshot tables + RLS
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS failure_taxonomy_snapshots (
    id                      BIGSERIAL PRIMARY KEY,
    model                   TEXT NOT NULL,
    domain                  TEXT NOT NULL,
    condition               TEXT NOT NULL,
    category                TEXT NOT NULL,
    episode_count           INTEGER NOT NULL DEFAULT 0 CHECK (episode_count >= 0),
    share_pct               NUMERIC(6, 2) NOT NULL DEFAULT 0,
    avg_cmi_score           NUMERIC(8, 6) NOT NULL DEFAULT 0,
    computed_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model, domain, condition, category)
);

CREATE INDEX IF NOT EXISTS failure_taxonomy_snapshots_model_idx
    ON failure_taxonomy_snapshots (model, condition);

CREATE TABLE IF NOT EXISTS cost_pareto_snapshots (
    id                      BIGSERIAL PRIMARY KEY,
    model                   TEXT NOT NULL,
    condition               TEXT NOT NULL,
    total_episodes          INTEGER NOT NULL DEFAULT 0 CHECK (total_episodes >= 0),
    resolved_episodes       INTEGER NOT NULL DEFAULT 0 CHECK (resolved_episodes >= 0),
    pass_rate               NUMERIC(8, 6) NOT NULL DEFAULT 0,
    total_cost_usd          NUMERIC(14, 6) NOT NULL DEFAULT 0,
    cost_per_episode_usd    NUMERIC(14, 6) NOT NULL DEFAULT 0,
    cost_per_resolved_usd   NUMERIC(14, 6),
    p50_latency_ms          INTEGER NOT NULL DEFAULT 0,
    p95_latency_ms          INTEGER NOT NULL DEFAULT 0,
    avg_cmi_score           NUMERIC(8, 6) NOT NULL DEFAULT 0,
    is_pareto_optimal       BOOLEAN NOT NULL DEFAULT FALSE,
    computed_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model, condition)
);

CREATE INDEX IF NOT EXISTS cost_pareto_snapshots_condition_idx
    ON cost_pareto_snapshots (condition, is_pareto_optimal);

ALTER TABLE failure_taxonomy_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE cost_pareto_snapshots ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS failure_taxonomy_snapshots_public_read ON failure_taxonomy_snapshots;
CREATE POLICY failure_taxonomy_snapshots_public_read ON failure_taxonomy_snapshots
    FOR SELECT USING (TRUE);

DROP POLICY IF EXISTS cost_pareto_snapshots_public_read ON cost_pareto_snapshots;
CREATE POLICY cost_pareto_snapshots_public_read ON cost_pareto_snapshots
    FOR SELECT USING (TRUE);

-- ---------------------------------------------------------------------------
-- 3) recompute_failure_taxonomy: Postgres parity for sql/views/failure_taxonomy.sql
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION recompute_failure_taxonomy(
    p_model TEXT DEFAULT NULL
) RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_scope TEXT := NULLIF(BTRIM(p_model), '');
    v_upserted INTEGER := 0;
BEGIN
    WITH classified AS (
        SELECT
            COALESCE(r.model, e.trajectory->>'model', 'unknown') AS model,
            e.domain,
            e.condition,
            CASE
                WHEN e.passed IS TRUE THEN 'passed'
                WHEN NULLIF(BTRIM(e.failure_category), '') IS NOT NULL THEN LOWER(BTRIM(e.failure_category))
                WHEN jsonb_array_length(COALESCE(e.trajectory->'score'->'forbidden_called', '[]'::JSONB)) > 0
                    THEN 'policy_violation'
                WHEN jsonb_array_length(COALESCE(e.trajectory->'score'->'missing_outputs', '[]'::JSONB)) > 0
                    THEN 'missing_output'
                WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'wrong_language'
                    THEN 'wrong_language'
                WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'address_violation'
                    THEN 'address_violation'
                WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'invariant_violation'
                    THEN 'invariant_violation'
                ELSE 'oracle_fail'
            END AS category,
            e.cmi_score
        FROM observatory_episodes e
        JOIN observatory_runs r ON r.run_id = e.run_id
        WHERE r.status = 'verified'
          AND (v_scope IS NULL OR COALESCE(r.model, e.trajectory->>'model', 'unknown') = v_scope)
    ),
    grouped AS (
        SELECT
            model,
            domain,
            condition,
            category,
            COUNT(*)::INTEGER AS episode_count,
            SUM(COUNT(*)) OVER (PARTITION BY model, domain, condition) AS group_total,
            ROUND(AVG(cmi_score)::NUMERIC, 6) AS avg_cmi_score
        FROM classified
        GROUP BY model, domain, condition, category
    ),
    upserted AS (
        INSERT INTO failure_taxonomy_snapshots (
            model, domain, condition, category,
            episode_count, share_pct, avg_cmi_score, computed_at
        )
        SELECT
            model,
            domain,
            condition,
            category,
            episode_count,
            ROUND(((episode_count::NUMERIC * 100.0) / NULLIF(group_total, 0)), 2),
            COALESCE(avg_cmi_score, 0),
            NOW()
        FROM grouped
        ON CONFLICT (model, domain, condition, category) DO UPDATE SET
            episode_count = EXCLUDED.episode_count,
            share_pct = EXCLUDED.share_pct,
            avg_cmi_score = EXCLUDED.avg_cmi_score,
            computed_at = EXCLUDED.computed_at
        RETURNING 1
    )
    SELECT COUNT(*)::INTEGER INTO v_upserted FROM upserted;

    DELETE FROM failure_taxonomy_snapshots fts
    WHERE (v_scope IS NULL OR fts.model = v_scope)
      AND NOT EXISTS (
          SELECT 1
          FROM observatory_episodes e
          JOIN observatory_runs r ON r.run_id = e.run_id
          WHERE r.status = 'verified'
            AND COALESCE(r.model, e.trajectory->>'model', 'unknown') = fts.model
            AND e.domain = fts.domain
            AND e.condition = fts.condition
            AND (
                CASE
                    WHEN e.passed IS TRUE THEN 'passed'
                    WHEN NULLIF(BTRIM(e.failure_category), '') IS NOT NULL THEN LOWER(BTRIM(e.failure_category))
                    WHEN jsonb_array_length(COALESCE(e.trajectory->'score'->'forbidden_called', '[]'::JSONB)) > 0
                        THEN 'policy_violation'
                    WHEN jsonb_array_length(COALESCE(e.trajectory->'score'->'missing_outputs', '[]'::JSONB)) > 0
                        THEN 'missing_output'
                    WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'wrong_language'
                        THEN 'wrong_language'
                    WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'address_violation'
                        THEN 'address_violation'
                    WHEN COALESCE(e.trajectory->'score'->'failure_labels', '[]'::JSONB) ? 'invariant_violation'
                        THEN 'invariant_violation'
                    ELSE 'oracle_fail'
                END
            ) = fts.category
      );

    INSERT INTO observatory_audit_log (event_type, actor, payload)
    VALUES (
        'failure_taxonomy_recomputed',
        'system',
        jsonb_build_object('model_scope', v_scope, 'rows_upserted', v_upserted)
    );

    RETURN v_upserted;
END;
$$;

-- ---------------------------------------------------------------------------
-- 4) recompute_cost_pareto: Postgres parity + Pareto frontier flag
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION recompute_cost_pareto(
    p_model TEXT DEFAULT NULL
) RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_scope TEXT := NULLIF(BTRIM(p_model), '');
    v_upserted INTEGER := 0;
BEGIN
    WITH verified AS (
        SELECT
            COALESCE(r.model, e.trajectory->>'model', 'unknown') AS model,
            e.condition,
            CASE WHEN e.passed IS TRUE THEN 1 ELSE 0 END AS passed_int,
            e.cost_usd,
            e.latency_ms,
            e.cmi_score
        FROM observatory_episodes e
        JOIN observatory_runs r ON r.run_id = e.run_id
        WHERE r.status = 'verified'
          AND (v_scope IS NULL OR COALESCE(r.model, e.trajectory->>'model', 'unknown') = v_scope)
    ),
    agg AS (
        SELECT
            model,
            condition,
            COUNT(*)::INTEGER AS total_episodes,
            SUM(passed_int)::INTEGER AS resolved_episodes,
            ROUND(AVG(passed_int::NUMERIC), 6) AS pass_rate,
            SUM(cost_usd)::NUMERIC(14, 6) AS total_cost_usd,
            ROUND(AVG(cost_usd)::NUMERIC, 6) AS cost_per_episode_usd,
            CASE
                WHEN SUM(passed_int) > 0 THEN ROUND((SUM(cost_usd) / SUM(passed_int))::NUMERIC, 6)
                ELSE NULL
            END AS cost_per_resolved_usd,
            COALESCE(ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY latency_ms)::NUMERIC)::INTEGER, 0) AS p50_latency_ms,
            COALESCE(ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms)::NUMERIC)::INTEGER, 0) AS p95_latency_ms,
            ROUND(AVG(cmi_score)::NUMERIC, 6) AS avg_cmi_score
        FROM verified
        GROUP BY model, condition
    ),
    upserted AS (
        INSERT INTO cost_pareto_snapshots (
            model, condition, total_episodes, resolved_episodes, pass_rate,
            total_cost_usd, cost_per_episode_usd, cost_per_resolved_usd,
            p50_latency_ms, p95_latency_ms, avg_cmi_score, computed_at
        )
        SELECT
            model, condition, total_episodes, resolved_episodes, pass_rate,
            total_cost_usd, cost_per_episode_usd, cost_per_resolved_usd,
            p50_latency_ms, p95_latency_ms, avg_cmi_score, NOW()
        FROM agg
        ON CONFLICT (model, condition) DO UPDATE SET
            total_episodes = EXCLUDED.total_episodes,
            resolved_episodes = EXCLUDED.resolved_episodes,
            pass_rate = EXCLUDED.pass_rate,
            total_cost_usd = EXCLUDED.total_cost_usd,
            cost_per_episode_usd = EXCLUDED.cost_per_episode_usd,
            cost_per_resolved_usd = EXCLUDED.cost_per_resolved_usd,
            p50_latency_ms = EXCLUDED.p50_latency_ms,
            p95_latency_ms = EXCLUDED.p95_latency_ms,
            avg_cmi_score = EXCLUDED.avg_cmi_score,
            computed_at = EXCLUDED.computed_at
        RETURNING 1
    )
    SELECT COUNT(*)::INTEGER INTO v_upserted FROM upserted;

    DELETE FROM cost_pareto_snapshots cps
    WHERE (v_scope IS NULL OR cps.model = v_scope)
      AND NOT EXISTS (
          SELECT 1
          FROM observatory_episodes e
          JOIN observatory_runs r ON r.run_id = e.run_id
          WHERE r.status = 'verified'
            AND COALESCE(r.model, e.trajectory->>'model', 'unknown') = cps.model
            AND e.condition = cps.condition
      );

    -- Recompute Pareto optimality globally across all models within each condition.
    UPDATE cost_pareto_snapshots target
    SET is_pareto_optimal = (
        target.resolved_episodes > 0
        AND target.cost_per_resolved_usd IS NOT NULL
        AND NOT EXISTS (
            SELECT 1
            FROM cost_pareto_snapshots other
            WHERE other.condition = target.condition
              AND other.model <> target.model
              AND other.resolved_episodes > 0
              AND other.cost_per_resolved_usd IS NOT NULL
              AND (
                  (other.pass_rate > target.pass_rate AND other.cost_per_resolved_usd <= target.cost_per_resolved_usd)
                  OR (other.pass_rate >= target.pass_rate AND other.cost_per_resolved_usd < target.cost_per_resolved_usd)
              )
        )
    );

    INSERT INTO observatory_audit_log (event_type, actor, payload)
    VALUES (
        'cost_pareto_recomputed',
        'system',
        jsonb_build_object('model_scope', v_scope, 'rows_upserted', v_upserted)
    );

    RETURN v_upserted;
END;
$$;

-- ---------------------------------------------------------------------------
-- 5) Synchronize submit_verified_run, quarantine_run, and add unquarantine_run
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION submit_verified_run(
    p_provenance JSONB,
    p_episodes JSONB
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_run_id TEXT;
    v_schema_version TEXT;
    v_git_commit TEXT;
    v_provenance_sha256 TEXT;
    v_created_at TIMESTAMPTZ;
    v_model TEXT;
    v_episode_count INTEGER := 0;
    v_inserted_run_id TEXT;
BEGIN
    IF p_provenance IS NULL OR jsonb_typeof(p_provenance) <> 'object' THEN
        RAISE EXCEPTION 'p_provenance must be a JSON object' USING ERRCODE = '22023';
    END IF;
    IF p_episodes IS NULL OR jsonb_typeof(p_episodes) <> 'array' THEN
        RAISE EXCEPTION 'p_episodes must be a JSON array' USING ERRCODE = '22023';
    END IF;

    v_schema_version := NULLIF(BTRIM(p_provenance->>'schema_version'), '');
    v_run_id := NULLIF(BTRIM(p_provenance->>'run_id'), '');
    v_git_commit := NULLIF(BTRIM(p_provenance->>'git_commit'), '');
    v_provenance_sha256 := NULLIF(BTRIM(p_provenance->>'provenance_sha256'), '');
    v_model := NULLIF(BTRIM(p_provenance->>'model'), '');
    v_created_at := COALESCE(
        NULLIF(p_provenance->>'created_at_utc', '')::TIMESTAMPTZ,
        NOW()
    );

    IF v_schema_version IS DISTINCT FROM 'banglatau.provenance/v1' THEN
        RAISE EXCEPTION 'schema_version must be banglatau.provenance/v1' USING ERRCODE = '22023';
    END IF;
    IF v_run_id IS NULL THEN
        RAISE EXCEPTION 'run_id is required' USING ERRCODE = '22023';
    END IF;
    IF v_git_commit IS NULL THEN
        RAISE EXCEPTION 'git_commit is required' USING ERRCODE = '22023';
    END IF;
    IF v_provenance_sha256 IS NULL THEN
        RAISE EXCEPTION 'provenance_sha256 is required' USING ERRCODE = '22023';
    END IF;

    INSERT INTO observatory_runs (
        run_id, schema_version, model, git_commit, git_dirty,
        docker_image_digest, uv_lock_sha256, sqlite_schema_sha256,
        sql_views_sha256, accel_backend, provenance_sha256, status,
        provenance, created_at_utc
    ) VALUES (
        v_run_id,
        v_schema_version,
        v_model,
        v_git_commit,
        COALESCE((p_provenance->>'git_dirty')::BOOLEAN, FALSE),
        NULLIF(p_provenance->>'docker_image_digest', ''),
        COALESCE(NULLIF(p_provenance->>'uv_lock_sha256', ''), 'missing'),
        COALESCE(NULLIF(p_provenance->>'sqlite_schema_sha256', ''), 'missing'),
        NULLIF(p_provenance->>'sql_views_sha256', ''),
        COALESCE(NULLIF(p_provenance->>'accel_backend', ''), 'python'),
        v_provenance_sha256,
        'verified',
        p_provenance,
        v_created_at
    )
    RETURNING run_id INTO v_inserted_run_id;

    INSERT INTO observatory_episodes (
        run_id, domain, condition, task_id, trial, passed,
        cost_usd, latency_ms, cmi_score, final_state_sha256,
        failure_category, trajectory
    )
    SELECT
        v_inserted_run_id,
        COALESCE(NULLIF(BTRIM(e.domain), ''), 'unknown'),
        COALESCE(NULLIF(BTRIM(e.condition), ''), 'unknown'),
        COALESCE(NULLIF(BTRIM(e.task_id), ''), 'unknown'),
        COALESCE(e.trial, 0),
        e.passed,
        COALESCE(e.cost_usd, 0)::NUMERIC(12, 6),
        COALESCE(e.latency_ms, 0),
        LEAST(GREATEST(COALESCE(e.cmi_score, 0)::NUMERIC(8, 6), 0), 1),
        NULLIF(BTRIM(e.final_state_sha256), ''),
        NULLIF(BTRIM(e.failure_category), ''),
        COALESCE(e.trajectory, '{}'::JSONB)
    FROM jsonb_to_recordset(p_episodes) AS e(
        domain TEXT,
        condition TEXT,
        task_id TEXT,
        trial INTEGER,
        passed BOOLEAN,
        cost_usd NUMERIC,
        latency_ms INTEGER,
        cmi_score NUMERIC,
        final_state_sha256 TEXT,
        failure_category TEXT,
        trajectory JSONB
    );

    GET DIAGNOSTICS v_episode_count = ROW_COUNT;

    INSERT INTO observatory_audit_log (event_type, run_id, actor, payload)
    VALUES (
        'run_submitted',
        v_inserted_run_id,
        COALESCE(NULLIF(p_provenance->>'actor', ''), 'publisher'),
        jsonb_build_object(
            'provenance_sha256', v_provenance_sha256,
            'episode_count', v_episode_count,
            'git_commit', v_git_commit
        )
    );

    PERFORM recompute_leaderboard_rollups(v_model);
    PERFORM recompute_failure_taxonomy(v_model);
    PERFORM recompute_cost_pareto(v_model);

    RETURN jsonb_build_object(
        'ok', TRUE,
        'run_id', v_inserted_run_id,
        'episodes_inserted', v_episode_count,
        'status', 'verified'
    );

EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION 'duplicate provenance_sha256 or run already exists'
            USING ERRCODE = '23505',
                  DETAIL = format('provenance_sha256=%s run_id=%s', v_provenance_sha256, v_run_id);
END;
$$;

CREATE OR REPLACE FUNCTION quarantine_run(
    p_run_id TEXT,
    p_reason TEXT,
    p_actor TEXT DEFAULT 'maintainer'
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_run_id TEXT;
    v_reason TEXT;
    v_actor TEXT;
    v_model TEXT;
    v_old_status observatory_run_status;
    v_rows INTEGER := 0;
BEGIN
    v_run_id := NULLIF(BTRIM(p_run_id), '');
    v_reason := NULLIF(BTRIM(p_reason), '');
    v_actor := COALESCE(NULLIF(BTRIM(p_actor), ''), 'maintainer');

    IF v_run_id IS NULL THEN
        RAISE EXCEPTION 'run_id is required' USING ERRCODE = '22023';
    END IF;
    IF v_reason IS NULL THEN
        RAISE EXCEPTION 'reason is required' USING ERRCODE = '22023';
    END IF;

    SELECT status, model INTO v_old_status, v_model
    FROM observatory_runs
    WHERE run_id = v_run_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'run not found: %', v_run_id USING ERRCODE = '22023';
    END IF;

    UPDATE observatory_runs
    SET status = 'quarantined'
    WHERE run_id = v_run_id;

    INSERT INTO observatory_audit_log (event_type, run_id, actor, payload)
    VALUES (
        'run_quarantined',
        v_run_id,
        v_actor,
        jsonb_build_object(
            'reason', v_reason,
            'previous_status', v_old_status::TEXT,
            'model', v_model
        )
    );

    v_rows := recompute_leaderboard_rollups(v_model);
    PERFORM recompute_failure_taxonomy(v_model);
    PERFORM recompute_cost_pareto(v_model);

    RETURN jsonb_build_object(
        'ok', TRUE,
        'run_id', v_run_id,
        'status', 'quarantined',
        'reason', v_reason,
        'leaderboard_rows_upserted', v_rows
    );
END;
$$;

CREATE OR REPLACE FUNCTION unquarantine_run(
    p_run_id TEXT,
    p_reason TEXT,
    p_actor TEXT DEFAULT 'maintainer'
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_run_id TEXT;
    v_reason TEXT;
    v_actor TEXT;
    v_model TEXT;
    v_old_status observatory_run_status;
    v_rows INTEGER := 0;
BEGIN
    v_run_id := NULLIF(BTRIM(p_run_id), '');
    v_reason := NULLIF(BTRIM(p_reason), '');
    v_actor := COALESCE(NULLIF(BTRIM(p_actor), ''), 'maintainer');

    IF v_run_id IS NULL THEN
        RAISE EXCEPTION 'run_id is required' USING ERRCODE = '22023';
    END IF;
    IF v_reason IS NULL THEN
        RAISE EXCEPTION 'reason is required' USING ERRCODE = '22023';
    END IF;

    SELECT status, model INTO v_old_status, v_model
    FROM observatory_runs
    WHERE run_id = v_run_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'run not found: %', v_run_id USING ERRCODE = '22023';
    END IF;
    IF v_old_status <> 'quarantined' THEN
        RAISE EXCEPTION 'run % is not quarantined (status=%)', v_run_id, v_old_status USING ERRCODE = '22023';
    END IF;

    UPDATE observatory_runs
    SET status = 'verified'
    WHERE run_id = v_run_id;

    INSERT INTO observatory_audit_log (event_type, run_id, actor, payload)
    VALUES (
        'run_unquarantined',
        v_run_id,
        v_actor,
        jsonb_build_object(
            'reason', v_reason,
            'previous_status', v_old_status::TEXT,
            'model', v_model
        )
    );

    v_rows := recompute_leaderboard_rollups(v_model);
    PERFORM recompute_failure_taxonomy(v_model);
    PERFORM recompute_cost_pareto(v_model);

    RETURN jsonb_build_object(
        'ok', TRUE,
        'run_id', v_run_id,
        'status', 'verified',
        'reason', v_reason,
        'leaderboard_rows_upserted', v_rows
    );
END;
$$;

-- ---------------------------------------------------------------------------
-- 6) compare_runs: paired regression & cost/latency diff between two runs
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION compare_runs(
    p_run_id_a TEXT,
    p_run_id_b TEXT
) RETURNS JSONB
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_a TEXT := NULLIF(BTRIM(p_run_id_a), '');
    v_b TEXT := NULLIF(BTRIM(p_run_id_b), '');
    v_run_a observatory_runs%ROWTYPE;
    v_run_b observatory_runs%ROWTYPE;
    v_shared INTEGER := 0;
    v_regressions INTEGER := 0;
    v_improvements INTEGER := 0;
    v_both_passed INTEGER := 0;
    v_both_failed INTEGER := 0;
    v_pass_rate_a NUMERIC := 0;
    v_pass_rate_b NUMERIC := 0;
    v_cost_a NUMERIC := 0;
    v_cost_b NUMERIC := 0;
    v_lat_a NUMERIC := 0;
    v_lat_b NUMERIC := 0;
    v_cmi_a NUMERIC := 0;
    v_cmi_b NUMERIC := 0;
    v_regressed_tasks JSONB := '[]'::JSONB;
BEGIN
    IF v_a IS NULL OR v_b IS NULL THEN
        RAISE EXCEPTION 'run_id_a and run_id_b are required' USING ERRCODE = '22023';
    END IF;
    IF v_a = v_b THEN
        RAISE EXCEPTION 'run_id_a and run_id_b must differ' USING ERRCODE = '22023';
    END IF;

    SELECT * INTO v_run_a FROM observatory_runs WHERE run_id = v_a;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'run_id_a not found: %', v_a USING ERRCODE = '22023';
    END IF;
    SELECT * INTO v_run_b FROM observatory_runs WHERE run_id = v_b;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'run_id_b not found: %', v_b USING ERRCODE = '22023';
    END IF;

    WITH paired AS (
        SELECT
            a.domain,
            a.condition,
            a.task_id,
            a.trial,
            COALESCE(a.passed, FALSE) AS a_passed,
            COALESCE(b.passed, FALSE) AS b_passed,
            a.cost_usd AS a_cost,
            b.cost_usd AS b_cost,
            a.latency_ms AS a_lat,
            b.latency_ms AS b_lat,
            a.cmi_score AS a_cmi,
            b.cmi_score AS b_cmi
        FROM observatory_episodes a
        JOIN observatory_episodes b
          ON a.domain = b.domain
         AND a.condition = b.condition
         AND a.task_id = b.task_id
         AND a.trial = b.trial
        WHERE a.run_id = v_a
          AND b.run_id = v_b
    )
    SELECT
        COUNT(*)::INTEGER,
        COUNT(*) FILTER (WHERE a_passed AND NOT b_passed)::INTEGER,
        COUNT(*) FILTER (WHERE NOT a_passed AND b_passed)::INTEGER,
        COUNT(*) FILTER (WHERE a_passed AND b_passed)::INTEGER,
        COUNT(*) FILTER (WHERE NOT a_passed AND NOT b_passed)::INTEGER,
        COALESCE(ROUND(AVG(CASE WHEN a_passed THEN 1.0 ELSE 0.0 END)::NUMERIC, 6), 0),
        COALESCE(ROUND(AVG(CASE WHEN b_passed THEN 1.0 ELSE 0.0 END)::NUMERIC, 6), 0),
        COALESCE(SUM(a_cost), 0),
        COALESCE(SUM(b_cost), 0),
        COALESCE(ROUND(AVG(a_lat)::NUMERIC, 2), 0),
        COALESCE(ROUND(AVG(b_lat)::NUMERIC, 2), 0),
        COALESCE(ROUND(AVG(a_cmi)::NUMERIC, 6), 0),
        COALESCE(ROUND(AVG(b_cmi)::NUMERIC, 6), 0)
    INTO
        v_shared, v_regressions, v_improvements, v_both_passed, v_both_failed,
        v_pass_rate_a, v_pass_rate_b, v_cost_a, v_cost_b, v_lat_a, v_lat_b,
        v_cmi_a, v_cmi_b
    FROM paired;

    SELECT COALESCE(jsonb_agg(item), '[]'::JSONB)
    INTO v_regressed_tasks
    FROM (
        SELECT format('%s/%s/%s#%s', a.domain, a.condition, a.task_id, a.trial) AS item
        FROM observatory_episodes a
        JOIN observatory_episodes b
          ON a.domain = b.domain
         AND a.condition = b.condition
         AND a.task_id = b.task_id
         AND a.trial = b.trial
        WHERE a.run_id = v_a
          AND b.run_id = v_b
          AND COALESCE(a.passed, FALSE) = TRUE
          AND COALESCE(b.passed, FALSE) = FALSE
        ORDER BY a.domain, a.condition, a.task_id, a.trial
        LIMIT 25
    ) sub;

    RETURN jsonb_build_object(
        'run_id_a', v_a,
        'run_id_b', v_b,
        'model_a', v_run_a.model,
        'model_b', v_run_b.model,
        'shared_trials', v_shared,
        'regressions', v_regressions,
        'improvements', v_improvements,
        'both_passed', v_both_passed,
        'both_failed', v_both_failed,
        'pass_rate_a', v_pass_rate_a,
        'pass_rate_b', v_pass_rate_b,
        'pass_rate_delta', ROUND((v_pass_rate_b - v_pass_rate_a)::NUMERIC, 6),
        'cost_delta_usd', ROUND((v_cost_b - v_cost_a)::NUMERIC, 6),
        'avg_latency_delta_ms', ROUND((v_lat_b - v_lat_a)::NUMERIC, 2),
        'avg_cmi_delta', ROUND((v_cmi_b - v_cmi_a)::NUMERIC, 6),
        'regressed_samples', v_regressed_tasks
    );
END;
$$;

-- ---------------------------------------------------------------------------
-- 7) get_arena_leaderboard: ranked Elo + optional C0..C24 condition breakdown
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION get_arena_leaderboard(
    p_condition TEXT DEFAULT NULL,
    p_limit INTEGER DEFAULT 50
) RETURNS TABLE (
    rank INTEGER,
    model TEXT,
    elo_rating NUMERIC(10, 4),
    bradley_terry_score NUMERIC(10, 4),
    matches INTEGER,
    wins INTEGER,
    losses INTEGER,
    ties INTEGER,
    win_rate NUMERIC(6, 4)
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_cond TEXT := UPPER(NULLIF(BTRIM(p_condition), ''));
    v_limit INTEGER := GREATEST(1, LEAST(COALESCE(p_limit, 50), 500));
BEGIN
    IF v_cond IS NOT NULL AND v_cond !~ '^C([0-9]|1[0-9]|2[0-4])$' THEN
        RAISE EXCEPTION 'condition must be one of C0..C24' USING ERRCODE = '22023';
    END IF;

    IF v_cond IS NULL THEN
        RETURN QUERY
        SELECT
            ROW_NUMBER() OVER (ORDER BY m.elo_rating DESC, m.matches DESC, m.model ASC)::INTEGER AS rank,
            m.model,
            m.elo_rating,
            m.bradley_terry_score,
            m.matches,
            m.wins,
            m.losses,
            m.ties,
            CASE
                WHEN m.matches > 0 THEN ROUND(((m.wins + 0.5 * m.ties) / m.matches)::NUMERIC, 4)
                ELSE 0.0000::NUMERIC(6, 4)
            END AS win_rate
        FROM arena_models m
        ORDER BY m.elo_rating DESC, m.matches DESC, m.model ASC
        LIMIT v_limit;
    ELSE
        RETURN QUERY
        WITH cond_outcomes AS (
            SELECT
                av.model_a AS model,
                CASE WHEN av.winner = 'a' THEN 1 ELSE 0 END AS win,
                CASE WHEN av.winner = 'b' THEN 1 ELSE 0 END AS loss,
                CASE WHEN av.winner = 'tie' THEN 1 ELSE 0 END AS tie
            FROM arena_votes av
            WHERE av.condition = v_cond
            UNION ALL
            SELECT
                av.model_b AS model,
                CASE WHEN av.winner = 'b' THEN 1 ELSE 0 END AS win,
                CASE WHEN av.winner = 'a' THEN 1 ELSE 0 END AS loss,
                CASE WHEN av.winner = 'tie' THEN 1 ELSE 0 END AS tie
            FROM arena_votes av
            WHERE av.condition = v_cond
        ),
        cond_agg AS (
            SELECT
                co.model,
                COUNT(*)::INTEGER AS c_matches,
                SUM(co.win)::INTEGER AS c_wins,
                SUM(co.loss)::INTEGER AS c_losses,
                SUM(co.tie)::INTEGER AS c_ties
            FROM cond_outcomes co
            GROUP BY co.model
        )
        SELECT
            ROW_NUMBER() OVER (ORDER BY m.elo_rating DESC, ca.c_matches DESC, m.model ASC)::INTEGER AS rank,
            m.model,
            m.elo_rating,
            m.bradley_terry_score,
            ca.c_matches AS matches,
            ca.c_wins AS wins,
            ca.c_losses AS losses,
            ca.c_ties AS ties,
            CASE
                WHEN ca.c_matches > 0 THEN ROUND(((ca.c_wins + 0.5 * ca.c_ties) / ca.c_matches)::NUMERIC, 4)
                ELSE 0.0000::NUMERIC(6, 4)
            END AS win_rate
        FROM cond_agg ca
        JOIN arena_models m ON m.model = ca.model
        ORDER BY m.elo_rating DESC, ca.c_matches DESC, m.model ASC
        LIMIT v_limit;
    END IF;
END;
$$;

COMMIT;
