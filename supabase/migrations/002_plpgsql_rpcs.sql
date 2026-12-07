-- 002_plpgsql_rpcs.sql
-- BanglaTau Observatory PL/pgSQL RPCs (PostgreSQL 16+)

BEGIN;

-- ---------------------------------------------------------------------------
-- recompute_leaderboard_rollups: unbiased pass^k from verified episodes.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION recompute_leaderboard_rollups(
    p_model TEXT DEFAULT NULL
) RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_count INTEGER := 0;
BEGIN
    -- Recompute per (model, domain, condition) for verified runs only.
    WITH verified_episodes AS (
        SELECT
            COALESCE(r.model, e.trajectory->>'model', 'unknown') AS model,
            e.domain,
            e.condition,
            e.task_id,
            e.trial,
            CASE WHEN e.passed IS TRUE THEN 1 ELSE 0 END AS passed_int,
            e.cost_usd
        FROM observatory_episodes e
        JOIN observatory_runs r ON r.run_id = e.run_id
        WHERE r.status = 'verified'
          AND (p_model IS NULL OR COALESCE(r.model, e.trajectory->>'model', 'unknown') = p_model)
    ),
    per_task AS (
        SELECT
            model,
            domain,
            condition,
            task_id,
            COUNT(*)::DOUBLE PRECISION AS n_trials,
            SUM(passed_int)::DOUBLE PRECISION AS c_passes,
            SUM(cost_usd)::NUMERIC(14, 6) AS task_cost_usd
        FROM verified_episodes
        GROUP BY model, domain, condition, task_id
    ),
    per_group AS (
        SELECT
            model,
            domain,
            condition,
            COUNT(*)::INTEGER AS n_tasks,
            AVG(CASE WHEN c_passes >= 1 THEN 1.0 ELSE 0.0 END) AS pass_at_1,
            AVG(
                CASE WHEN c_passes >= 2 THEN (c_passes * (c_passes - 1.0)) / NULLIF(n_trials * (n_trials - 1.0), 0)
                     ELSE 0.0 END
            ) AS pass_at_2,
            AVG(
                CASE WHEN c_passes >= 3 THEN (c_passes * (c_passes - 1.0) * (c_passes - 2.0))
                                              / NULLIF(n_trials * (n_trials - 1.0) * (n_trials - 2.0), 0)
                     ELSE 0.0 END
            ) AS pass_at_3,
            AVG(
                CASE WHEN c_passes >= 4 THEN (c_passes * (c_passes - 1.0) * (c_passes - 2.0) * (c_passes - 3.0))
                                              / NULLIF(n_trials * (n_trials - 1.0) * (n_trials - 2.0) * (n_trials - 3.0), 0)
                     ELSE 0.0 END
            ) AS pass_at_4,
            SUM(task_cost_usd)::NUMERIC(14, 6) AS total_cost_usd,
            SUM(CASE WHEN c_passes >= 1 THEN 1 ELSE 0 END)::INTEGER AS n_resolved
        FROM per_task
        GROUP BY model, domain, condition
    ),
    with_c0 AS (
        SELECT
            g.*,
            (g.pass_at_1 - c0.pass_at_1) AS c0_delta
        FROM per_group g
        LEFT JOIN per_group c0
          ON c0.model = g.model AND c0.domain = g.domain AND c0.condition = 'C0'
    ),
    upserted AS (
        INSERT INTO leaderboard_snapshots (
            model, domain, condition, n_tasks,
            pass_at_1, pass_at_2, pass_at_3, pass_at_4,
            total_cost_usd, cost_per_resolved_usd, c0_delta, computed_at
        )
        SELECT
            model,
            domain,
            condition,
            n_tasks,
            ROUND(pass_at_1::NUMERIC, 6),
            ROUND(pass_at_2::NUMERIC, 6),
            ROUND(pass_at_3::NUMERIC, 6),
            ROUND(pass_at_4::NUMERIC, 6),
            total_cost_usd,
            CASE WHEN n_resolved > 0 THEN ROUND((total_cost_usd / n_resolved)::NUMERIC, 6) ELSE NULL END,
            ROUND(c0_delta::NUMERIC, 6),
            NOW()
        FROM with_c0
        ON CONFLICT (model, domain, condition) DO UPDATE SET
            n_tasks = EXCLUDED.n_tasks,
            pass_at_1 = EXCLUDED.pass_at_1,
            pass_at_2 = EXCLUDED.pass_at_2,
            pass_at_3 = EXCLUDED.pass_at_3,
            pass_at_4 = EXCLUDED.pass_at_4,
            total_cost_usd = EXCLUDED.total_cost_usd,
            cost_per_resolved_usd = EXCLUDED.cost_per_resolved_usd,
            c0_delta = EXCLUDED.c0_delta,
            computed_at = EXCLUDED.computed_at
        RETURNING 1
    )
    SELECT COUNT(*)::INTEGER INTO v_count FROM upserted;

    -- Remove stale snapshots for models no longer present in verified runs (or quarantined-only).
    DELETE FROM leaderboard_snapshots ls
    WHERE (p_model IS NULL OR ls.model = p_model)
      AND NOT EXISTS (
          SELECT 1
          FROM observatory_episodes e
          JOIN observatory_runs r ON r.run_id = e.run_id
          WHERE r.status = 'verified'
            AND COALESCE(r.model, e.trajectory->>'model', 'unknown') = ls.model
            AND e.domain = ls.domain
            AND e.condition = ls.condition
      );

    INSERT INTO observatory_audit_log (event_type, actor, payload)
    VALUES (
        'leaderboard_recomputed',
        'system',
        jsonb_build_object('model_scope', p_model, 'rows_upserted', v_count)
    );

    RETURN v_count;
END;
$$;


-- ---------------------------------------------------------------------------
-- submit_verified_run: atomically ingest a sealed run + episodes.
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
        run_id,
        schema_version,
        model,
        git_commit,
        git_dirty,
        docker_image_digest,
        uv_lock_sha256,
        sqlite_schema_sha256,
        sql_views_sha256,
        accel_backend,
        provenance_sha256,
        status,
        provenance,
        created_at_utc
    ) VALUES (
        v_run_id,
        v_schema_version,
        NULLIF(p_provenance->>'model', ''),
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
        run_id,
        domain,
        condition,
        task_id,
        trial,
        passed,
        cost_usd,
        latency_ms,
        cmi_score,
        final_state_sha256,
        failure_category,
        trajectory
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

    -- Refresh rollups for this model (or all if model unknown).
    PERFORM recompute_leaderboard_rollups(NULLIF(p_provenance->>'model', ''));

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

-- ---------------------------------------------------------------------------
-- record_arena_vote: Elo update with deterministic row locking.
-- ---------------------------------------------------------------------------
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
    IF v_condition NOT IN ('C0', 'C1', 'C2', 'C3') THEN
        RAISE EXCEPTION 'condition must be one of C0..C3' USING ERRCODE = '22023';
    END IF;
    IF v_voter IS NULL THEN
        RAISE EXCEPTION 'voter_fingerprint_hash is required' USING ERRCODE = '22023';
    END IF;

    -- Cooldown: reject rapid duplicate vote from same voter on same unordered pair.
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

    -- Ensure both model rows exist.
    INSERT INTO arena_models (model) VALUES (v_a) ON CONFLICT (model) DO NOTHING;
    INSERT INTO arena_models (model) VALUES (v_b) ON CONFLICT (model) DO NOTHING;

    -- Deterministic lock order prevents deadlocks.
    FOR v_row_a IN
        SELECT * FROM arena_models WHERE model IN (v_a, v_b) ORDER BY model FOR UPDATE
    LOOP
        IF v_row_a.model = v_a THEN
            -- keep
            NULL;
        END IF;
    END LOOP;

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
        wins = wins + CASE WHEN (v_winner = 'a') THEN 1 ELSE 0 END,
        losses = losses + CASE WHEN (v_winner = 'b') THEN 1 ELSE 0 END,
        ties = ties + CASE WHEN (v_winner = 'tie') THEN 1 ELSE 0 END,
        updated_at = NOW()
    WHERE model = v_a;

    UPDATE arena_models
    SET elo_rating = ROUND(v_new_rb::NUMERIC, 4),
        bradley_terry_score = ROUND(v_new_rb::NUMERIC, 4),
        matches = matches + 1,
        wins = wins + CASE WHEN (v_winner = 'b') THEN 1 ELSE 0 END,
        losses = losses + CASE WHEN (v_winner = 'a') THEN 1 ELSE 0 END,
        ties = ties + CASE WHEN (v_winner = 'tie') THEN 1 ELSE 0 END,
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

COMMIT;
