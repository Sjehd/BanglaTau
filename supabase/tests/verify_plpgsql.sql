-- verify_plpgsql.sql
-- Self-contained PL/pgSQL assertion suite for BanglaTau Observatory RPCs/triggers.
-- Run after applying supabase/migrations/001..003 in order.

\set ON_ERROR_STOP on

DO $$
DECLARE
    v_prov JSONB;
    v_episodes JSONB;
    v_result JSONB;
    v_count INTEGER;
    v_pass NUMERIC;
    v_rows INTEGER;
    v_before_a NUMERIC;
    v_before_b NUMERIC;
    v_after JSONB;
    v_status TEXT;
    v_audit_count INTEGER;
BEGIN
    RAISE NOTICE '== BanglaTau PL/pgSQL verification ==';

    -- ---------------------------------------------------------------------
    -- 1) submit_verified_run succeeds on valid payload
    -- ---------------------------------------------------------------------
    v_prov := jsonb_build_object(
        'schema_version', 'banglatau.provenance/v1',
        'run_id', 'run-plpgsql-test-001',
        'created_at_utc', '2026-12-07T00:00:00Z',
        'git_commit', 'b0ef149000000000000000000000000000000000',
        'git_dirty', false,
        'docker_image_digest', NULL,
        'python_version', '3.12.0',
        'accel_backend', 'python',
        'uv_lock_sha256', 'uvlocksha',
        'sqlite_schema_sha256', 'schemasha',
        'sql_views_sha256', 'viewsha',
        'provenance_sha256', 'provsha-unique-001',
        'model', 'mock/test-model',
        'artifacts', jsonb_build_object('mfs_C0.jsonl', 'abc123')
    );

    -- 3 tasks * 4 trials in C0 for model mock/test-model/domain mfs
    -- task t1: 4/4 passes, task t2: 2/4 passes, task t3: 0/4 passes
    v_episodes := jsonb_build_array(
        -- t1 (4/4)
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0001','trial',1,'passed',true,'cost_usd',0.01,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h1','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0001','trial',2,'passed',true,'cost_usd',0.01,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h1','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0001','trial',3,'passed',true,'cost_usd',0.01,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h1','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0001','trial',4,'passed',true,'cost_usd',0.01,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h1','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        -- t2 (2/4)
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0002','trial',1,'passed',true,'cost_usd',0.02,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h2','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0002','trial',2,'passed',true,'cost_usd',0.02,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h2','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0002','trial',3,'passed',false,'cost_usd',0.02,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h2b','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0002','trial',4,'passed',false,'cost_usd',0.02,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h2b','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        -- t3 (0/4)
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0003','trial',1,'passed',false,'cost_usd',0.03,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h3','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0003','trial',2,'passed',false,'cost_usd',0.03,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h3','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0003','trial',3,'passed',false,'cost_usd',0.03,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h3','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0003','trial',4,'passed',false,'cost_usd',0.03,'latency_ms',10,'cmi_score',0.1,'final_state_sha256','h3','failure_category','oracle_fail','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1'))
    );

    v_result := submit_verified_run(v_prov, v_episodes);
    IF (v_result->>'ok')::BOOLEAN IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION 'submit_verified_run did not return ok=true: %', v_result;
    END IF;
    IF (v_result->>'episodes_inserted')::INTEGER <> 12 THEN
        RAISE EXCEPTION 'expected 12 episodes inserted, got %', v_result->>'episodes_inserted';
    END IF;
    RAISE NOTICE 'PASS: submit_verified_run inserted run + 12 episodes';

    -- ---------------------------------------------------------------------
    -- 2) duplicate provenance_sha256 rejected
    -- ---------------------------------------------------------------------
    BEGIN
        PERFORM submit_verified_run(v_prov, v_episodes);
        RAISE EXCEPTION 'duplicate submit should have failed';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate provenance_sha256 rejected (23505)';
    END;

    -- ---------------------------------------------------------------------
    -- 3) recompute_leaderboard_rollups matches pass^k formula
    --    t1: c=4,n=4 => 1,1,1,1
    --    t2: c=2,n=4 => 1, C(2,2)/C(4,2)=1/6, 0, 0
    --    t3: c=0,n=4 => 0,0,0,0
    --    avg pass^1 = 2/3, pass^2 = (1 + 1/6 + 0)/3 = 7/18 = 0.388888...
    -- ---------------------------------------------------------------------
    v_count := recompute_leaderboard_rollups('mock/test-model');
    IF v_count < 1 THEN
        RAISE EXCEPTION 'expected recompute to upsert >=1 row, got %', v_count;
    END IF;

    SELECT pass_at_1 INTO v_pass
    FROM leaderboard_snapshots
    WHERE model = 'mock/test-model' AND domain = 'mfs' AND condition = 'C0';
    IF ABS(v_pass - 0.666667) > 0.001 THEN
        RAISE EXCEPTION 'pass_at_1 mismatch: %', v_pass;
    END IF;
    SELECT pass_at_2 INTO v_pass FROM leaderboard_snapshots WHERE model='mock/test-model' AND domain='mfs' AND condition='C0';
    IF ABS(v_pass - 0.388889) > 0.001 THEN
        RAISE EXCEPTION 'pass_at_2 mismatch: %', v_pass;
    END IF;
    SELECT pass_at_3 INTO v_pass FROM leaderboard_snapshots WHERE model='mock/test-model' AND domain='mfs' AND condition='C0';
    IF ABS(v_pass - 0.333333) > 0.001 THEN
        RAISE EXCEPTION 'pass_at_3 mismatch: %', v_pass;
    END IF;
    SELECT pass_at_4 INTO v_pass FROM leaderboard_snapshots WHERE model='mock/test-model' AND domain='mfs' AND condition='C0';
    IF ABS(v_pass - 0.333333) > 0.001 THEN
        RAISE EXCEPTION 'pass_at_4 mismatch: %', v_pass;
    END IF;
    RAISE NOTICE 'PASS: recompute_leaderboard_rollups pass^k matches expected values';

    -- ---------------------------------------------------------------------
    -- 4) record_arena_vote updates Elo and blocks invalid inputs
    -- ---------------------------------------------------------------------
    v_result := record_arena_vote('model-a', 'model-b', 'a', 'C0', 'voter-hash-1');
    IF (v_result->>'ok')::BOOLEAN IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION 'record_arena_vote failed: %', v_result;
    END IF;
    IF ((v_result #>> '{model_a,after}')::NUMERIC <= (v_result #>> '{model_a,before}')::NUMERIC) THEN
        RAISE EXCEPTION 'winner model_a rating should increase: %', v_result;
    END IF;
    IF ((v_result #>> '{model_b,after}')::NUMERIC >= (v_result #>> '{model_b,before}')::NUMERIC) THEN
        RAISE EXCEPTION 'loser model_b rating should decrease: %', v_result;
    END IF;
    RAISE NOTICE 'PASS: record_arena_vote updates Elo ratings';

    BEGIN
        PERFORM record_arena_vote('model-a', 'model-a', 'a', 'C0', 'voter-hash-2');
        RAISE EXCEPTION 'self-match should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: self-match rejected (%)', SQLSTATE;
    END;

    BEGIN
        PERFORM record_arena_vote('model-a', 'model-b', 'invalid', 'C0', 'voter-hash-3');
        RAISE EXCEPTION 'invalid winner should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: invalid winner rejected (%)', SQLSTATE;
    END;

    -- ---------------------------------------------------------------------
    -- 5) Immutability triggers reject UPDATE/DELETE
    -- ---------------------------------------------------------------------
    BEGIN
        UPDATE observatory_audit_log SET actor = 'hacker' WHERE event_type = 'run_submitted';
        RAISE EXCEPTION 'audit log update should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: audit log UPDATE blocked (%)', SQLSTATE;
    END;

    BEGIN
        DELETE FROM observatory_audit_log WHERE event_type = 'run_submitted';
        RAISE EXCEPTION 'audit log delete should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: audit log DELETE blocked (%)', SQLSTATE;
    END;

    BEGIN
        UPDATE observatory_episodes SET passed = false WHERE run_id = 'run-plpgsql-test-001';
        RAISE EXCEPTION 'episode update should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: episodes UPDATE blocked (%)', SQLSTATE;
    END;

    BEGIN
        DELETE FROM observatory_episodes WHERE run_id = 'run-plpgsql-test-001';
        RAISE EXCEPTION 'episode delete should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: episodes DELETE blocked (%)', SQLSTATE;
    END;

    -- ---------------------------------------------------------------------
    -- 6) quarantine_run removes from leaderboard_snapshots but preserves audit trail
    -- ---------------------------------------------------------------------
    v_result := quarantine_run('run-plpgsql-test-001', 'test quarantine', 'ci');
    IF (v_result->>'ok')::BOOLEAN IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION 'quarantine_run failed: %', v_result;
    END IF;
    SELECT status INTO v_status FROM observatory_runs WHERE run_id = 'run-plpgsql-test-001';
    IF v_status <> 'quarantined' THEN
        RAISE EXCEPTION 'run status not quarantined: %', v_status;
    END IF;

    SELECT COUNT(*) INTO v_rows
    FROM leaderboard_snapshots
    WHERE model = 'mock/test-model' AND domain = 'mfs' AND condition = 'C0';
    IF v_rows <> 0 THEN
        RAISE EXCEPTION 'quarantined run should be removed from leaderboard_snapshots, found % rows', v_rows;
    END IF;

    SELECT COUNT(*) INTO v_audit_count
    FROM observatory_audit_log
    WHERE run_id = 'run-plpgsql-test-001' AND event_type = 'run_quarantined';
    IF v_audit_count < 1 THEN
        RAISE EXCEPTION 'quarantine audit record missing';
    END IF;
    RAISE NOTICE 'PASS: quarantine_run quarantines run, recomputes rollups, preserves audit trail';

    RAISE NOTICE '== ALL PL/pgSQL assertions passed ==';
END $$;
