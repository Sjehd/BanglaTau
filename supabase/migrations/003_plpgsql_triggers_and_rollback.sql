-- 003_plpgsql_triggers_and_rollback.sql
-- Immutability triggers and safe quarantine/rollback RPC.

BEGIN;

-- ---------------------------------------------------------------------------
-- Immutability: audit log is append-only.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'observatory_audit_log is append-only; % is not allowed', TG_OP
        USING ERRCODE = '42501';
END;
$$;

DROP TRIGGER IF EXISTS trg_observatory_audit_log_immutable ON observatory_audit_log;
CREATE TRIGGER trg_observatory_audit_log_immutable
BEFORE UPDATE OR DELETE ON observatory_audit_log
FOR EACH ROW
EXECUTE FUNCTION prevent_audit_log_mutation();

-- ---------------------------------------------------------------------------
-- Immutability: verified trajectory episodes cannot be silently edited.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION prevent_sealed_episode_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'observatory_episodes are immutable once ingested; % is not allowed', TG_OP
        USING ERRCODE = '42501';
END;
$$;

DROP TRIGGER IF EXISTS trg_observatory_episodes_immutable ON observatory_episodes;
CREATE TRIGGER trg_observatory_episodes_immutable
BEFORE UPDATE OR DELETE ON observatory_episodes
FOR EACH ROW
EXECUTE FUNCTION prevent_sealed_episode_mutation();

-- ---------------------------------------------------------------------------
-- quarantine_run: mark run as quarantined, preserve audit trail, recompute rollups.
-- ---------------------------------------------------------------------------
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

    RETURN jsonb_build_object(
        'ok', TRUE,
        'run_id', v_run_id,
        'status', 'quarantined',
        'reason', v_reason,
        'leaderboard_rows_upserted', v_rows
    );
END;
$$;

COMMIT;
