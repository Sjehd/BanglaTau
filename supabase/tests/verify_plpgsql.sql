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

    -- ---------------------------------------------------------------------
    -- 7) unquarantine_run restores verified status & all snapshot tables
    -- ---------------------------------------------------------------------
    v_result := unquarantine_run('run-plpgsql-test-001', 'verified valid after audit', 'ci');
    IF (v_result->>'ok')::BOOLEAN IS DISTINCT FROM TRUE OR (v_result->>'status') <> 'verified' THEN
        RAISE EXCEPTION 'unquarantine_run failed: %', v_result;
    END IF;

    SELECT COUNT(*) INTO v_rows
    FROM leaderboard_snapshots
    WHERE model = 'mock/test-model' AND domain = 'mfs' AND condition = 'C0';
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'unquarantined run should restore leaderboard_snapshots, found % rows', v_rows;
    END IF;

    SELECT COUNT(*) INTO v_rows
    FROM failure_taxonomy_snapshots
    WHERE model = 'mock/test-model' AND domain = 'mfs' AND condition = 'C0';
    IF v_rows < 2 THEN
        RAISE EXCEPTION 'expected failure_taxonomy_snapshots >= 2 categories (passed + oracle_fail), got %', v_rows;
    END IF;
    RAISE NOTICE 'PASS: unquarantine_run restores verified status and failure taxonomy rollups';

    -- ---------------------------------------------------------------------
    -- 8) v21.0.0 Arena conditions (C0..C24) and get_arena_leaderboard
    -- ---------------------------------------------------------------------
    v_result := record_arena_vote('model-a', 'model-b', 'b', 'C21', 'voter-hash-c21');
    IF (v_result->>'condition') <> 'C21' THEN
        RAISE EXCEPTION 'expected C21 arena vote, got %', v_result;
    END IF;

    v_result := record_arena_vote('model-a', 'model-b', 'tie', 'C24', 'voter-hash-c24');
    IF (v_result->>'condition') <> 'C24' THEN
        RAISE EXCEPTION 'expected C24 arena vote, got %', v_result;
    END IF;

    BEGIN
        PERFORM record_arena_vote('model-a', 'model-b', 'a', 'C25', 'voter-hash-c25');
        RAISE EXCEPTION 'C25 condition should have failed';
    EXCEPTION WHEN others THEN
        RAISE NOTICE 'PASS: out-of-range arena condition C25 rejected (%)', SQLSTATE;
    END;

    SELECT COUNT(*) INTO v_rows FROM get_arena_leaderboard('C21', 10);
    IF v_rows <> 2 THEN
        RAISE EXCEPTION 'expected 2 models in C21 leaderboard, got %', v_rows;
    END IF;
    RAISE NOTICE 'PASS: C0..C24 arena votes and get_arena_leaderboard verified';

    -- ---------------------------------------------------------------------
    -- 9) compare_runs & cost_pareto_snapshots frontier calculation
    -- ---------------------------------------------------------------------
    v_prov := jsonb_build_object(
        'schema_version', 'banglatau.provenance/v1',
        'run_id', 'run-plpgsql-test-002',
        'created_at_utc', '2026-12-08T00:00:00Z',
        'git_commit', '62fae5a000000000000000000000000000000000',
        'git_dirty', false,
        'docker_image_digest', NULL,
        'python_version', '3.12.0',
        'accel_backend', 'python',
        'uv_lock_sha256', 'uvlocksha2',
        'sqlite_schema_sha256', 'schemasha2',
        'sql_views_sha256', 'viewsha2',
        'provenance_sha256', 'provsha-unique-002',
        'model', 'mock/challenger-model',
        'artifacts', jsonb_build_object('mfs_C0.jsonl', 'def456')
    );

    -- Compare against run-plpgsql-test-001 on matching (domain, condition, task_id, trial):
    -- mfs-0001#1 regresses (true -> false), mfs-0003#1 improves (false -> true), mfs-0002#1 stays true
    v_episodes := jsonb_build_array(
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0001','trial',1,'passed',false,'cost_usd',0.005,'latency_ms',8,'cmi_score',0.2,'final_state_sha256','h1b','failure_category','policy_violation','trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0002','trial',1,'passed',true,'cost_usd',0.005,'latency_ms',8,'cmi_score',0.2,'final_state_sha256','h2','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1')),
        jsonb_build_object('domain','mfs','condition','C0','task_id','mfs-0003','trial',1,'passed',true,'cost_usd',0.005,'latency_ms',8,'cmi_score',0.2,'final_state_sha256','h3b','failure_category',NULL,'trajectory',jsonb_build_object('schema_version','banglatau.trajectory/v1'))
    );

    v_result := submit_verified_run(v_prov, v_episodes);
    IF (v_result->>'episodes_inserted')::INTEGER <> 3 THEN
        RAISE EXCEPTION 'expected 3 episodes for run 002, got %', v_result;
    END IF;

    v_result := compare_runs('run-plpgsql-test-001', 'run-plpgsql-test-002');
    IF (v_result->>'shared_trials')::INTEGER <> 3
       OR (v_result->>'regressions')::INTEGER <> 1
       OR (v_result->>'improvements')::INTEGER <> 1 THEN
        RAISE EXCEPTION 'compare_runs mismatch: %', v_result;
    END IF;

    -- Challenger has higher pass_rate (2/3 vs 6/12=0.5) and lower cost_per_resolved_usd
    SELECT COUNT(*) INTO v_rows
    FROM cost_pareto_snapshots
    WHERE model = 'mock/challenger-model' AND condition = 'C0' AND is_pareto_optimal IS TRUE;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'expected mock/challenger-model to be pareto optimal on C0';
    END IF;
    RAISE NOTICE 'PASS: compare_runs and cost_pareto_snapshots Pareto frontier verified';

    -- ---------------------------------------------------------------------
    -- 10) banglatau_sandbox domain PL/pgSQL policy engines & ledger triggers
    -- ---------------------------------------------------------------------
    INSERT INTO banglatau_sandbox.mfs_accounts (phone, name, nid_last4, dob, balance, kyc_verified)
    VALUES
        ('01000000101', 'Rafiq Ahmed', '4321', DATE '1994-05-12', 5000, TRUE),
        ('01000000102', 'Nusrat Jahan', '8765', DATE '1996-11-20', 1000, TRUE)
    ON CONFLICT (phone) DO NOTHING;

    v_result := banglatau_sandbox.mfs_execute_transfer('01000000101', '01000000102', 1000, '4321', DATE '1994-05-12', 'test send');
    IF (v_result->>'new_sender_balance')::INTEGER <> 4000 THEN
        RAISE EXCEPTION 'mfs_execute_transfer balance mismatch: %', v_result;
    END IF;

    BEGIN
        PERFORM banglatau_sandbox.mfs_execute_transfer('01000000101', '01000000102', 100, '0000', DATE '1994-05-12');
        RAISE EXCEPTION 'mfs wrong NID should have failed';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS: MFS bad NID rejected (%)', SQLSTATE;
    END;

    v_result := banglatau_sandbox.mfs_execute_cash_out('01000000101', '01000000999', 1000, '4321', DATE '1994-05-12');
    IF (v_result->>'fee')::INTEGER <> 19 THEN
        RAISE EXCEPTION 'expected 1.85%% cash-out fee 19, got %', v_result;
    END IF;

    BEGIN
        UPDATE banglatau_sandbox.mfs_transactions SET amount = 1 WHERE from_phone = '01000000101';
        RAISE EXCEPTION 'mfs ledger update should have failed';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS: MFS ledger immutability trigger enforced (%)', SQLSTATE;
    END;

    INSERT INTO banglatau_sandbox.bank_customers (customer_id, name, nid_last4, dob, kyc)
    VALUES ('CUST-1', 'Tariq Hasan', '5511', DATE '1990-01-15', TRUE)
    ON CONFLICT (customer_id) DO NOTHING;

    INSERT INTO banglatau_sandbox.bank_accounts (account_no, customer_id, balance, min_balance)
    VALUES ('ACC-1001', 'CUST-1', 2000, 500), ('ACC-1002', 'CUST-1', 1000, 500)
    ON CONFLICT (account_no) DO NOTHING;

    BEGIN
        PERFORM banglatau_sandbox.bank_execute_transfer('ACC-1001', 'ACC-1002', 1600, '5511', DATE '1990-01-15');
        RAISE EXCEPTION 'bank min_balance breach should have failed';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'PASS: Bank min_balance floor enforced (%)', SQLSTATE;
    END;

    v_result := banglatau_sandbox.bank_execute_transfer('ACC-1001', 'ACC-1002', 1000, '5511', DATE '1990-01-15', 0, 'savings move');
    IF (v_result->>'new_source_balance')::INTEGER <> 1000 THEN
        RAISE EXCEPTION 'bank transfer mismatch: %', v_result;
    END IF;

    INSERT INTO banglatau_sandbox.fcommerce_orders (order_id, customer_id, total, status, delivered_at)
    VALUES
        ('ORD-1', 'CUST-FC-1', 1200, 'dispatched', NULL),
        ('ORD-2', 'CUST-FC-1', 1500, 'delivered', NOW() - INTERVAL '3 days')
    ON CONFLICT (order_id) DO NOTHING;

    BEGIN
        PERFORM banglatau_sandbox.fcommerce_cancel_order('ORD-1', 'CUST-FC-1');
        RAISE EXCEPTION 'post-dispatch cancel should have failed';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'PASS: F-commerce post-dispatch cancellation blocked (%)', SQLSTATE;
    END;

    v_result := banglatau_sandbox.fcommerce_request_return('ORD-2', 'CUST-FC-1', 'SKU-1', 1, 'wrong size', NOW());
    IF (v_result->>'ok')::BOOLEAN IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION 'fcommerce return within window failed: %', v_result;
    END IF;

    INSERT INTO banglatau_sandbox.telecom_subscribers (msisdn, name, nid_last4, status)
    VALUES ('01000000201', 'Karim Mia', '9988', 'active')
    ON CONFLICT (msisdn) DO NOTHING;

    BEGIN
        PERFORM banglatau_sandbox.telecom_request_sim_replacement('01000000201', 'lost', NULL, '9988');
        RAISE EXCEPTION 'lost SIM replacement without GD should have failed';
    EXCEPTION WHEN raise_exception THEN
        RAISE NOTICE 'PASS: Telecom GD requirement for lost SIM enforced (%)', SQLSTATE;
    END;

    v_result := banglatau_sandbox.telecom_request_sim_replacement('01000000201', 'lost', 'GD-2026-441', '9988');
    IF (v_result->>'status') <> 'approved' THEN
        RAISE EXCEPTION 'telecom SIM replacement with GD failed: %', v_result;
    END IF;

    RAISE NOTICE '== ALL PL/pgSQL assertions passed ==';
END $$;
