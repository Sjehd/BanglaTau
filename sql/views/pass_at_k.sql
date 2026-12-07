-- pass_at_k.sql — Unbiased pass^1..pass^k grouped by model, domain, condition
-- Derives from bangla.trajectory/v1 NDJSON logs via DuckDB read_ndjson_auto('results/**/*.jsonl', filename=true)
--
-- Uses the flat columns exposed by DuckDB (agent_model, domain, condition, task_id, trial, reward, failure_labels, etc.)
-- The τ-bench unbiased pass^k formula: pass^k = C(c, k) / C(n, k)
-- where c = #passed trials, n = #total trials, computed per task then averaged.
--
-- Core C0–C3 conditions are separated from experimental conditions.

CREATE OR REPLACE VIEW pass_at_k AS
WITH per_task AS (
    SELECT
        agent_model                     AS model,
        domain,
        condition,
        task_id,
        -- reward==1 means passed (oracle ok) for that trial's episode
        MAX(CAST(score.reward AS INTEGER)) AS any_pass,  -- at least one pass per task
        COUNT(*)                         AS n_trials,
        SUM(CAST(score.reward AS INTEGER)) AS c_passes
    FROM read_ndjson_auto('results/**/*.jsonl', filename=true)
    GROUP BY agent_model, domain, condition, task_id
),
task_aggregates AS (
    SELECT
        model,
        domain,
        condition,
        n_trials,
        c_passes
    FROM per_task
)
SELECT
    model,
    condition,
    -- pass^1: at least one trial passes
    AVG(CASE WHEN c_passes >= 1 THEN 1.0 ELSE 0.0 END)                                            AS pass_hat_1,
    -- pass^2: at least two trials pass (unbiased)
    AVG(CASE WHEN c_passes >= 2 THEN (c_passes * (c_passes - 1.0))
                         ELSE 0.0 END
         / NULLIF(n_trials * (n_trials - 1.0), 0)                                              AS pass_hat_2,
    -- pass^3: at least three trials pass (unbiased)
    AVG(CASE WHEN c_passes >= 3 THEN (c_passes * (c_passes - 1.0) * (c_passes - 2.0))
                         ELSE 0.0 END
         / NULLIF(n_trials * (n_trials - 1.0) * (n_trials - 2.0), 0)                            AS pass_hat_3,
    -- pass^4: all four trials pass (unbiased)
    AVG(CASE WHEN c_passes >= 4 THEN (c_passes * (c_passes - 1.0) * (c_passes - 2.0) * (c_passes - 3.0))
                         ELSE 0.0 END
         / NULLIF(n_trials * (n_trials - 1.0) * (n_trials - 2.0) * (n_trials - 3.0), 0)             AS pass_hat_4
FROM task_aggregates
GROUP BY model, condition;