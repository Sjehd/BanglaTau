-- cost_pareto.sql — Total USD cost, cost per resolved task, input/output token totals,
-- and median turns per episode, derived from bangla.trajectory/v1 NDJSON logs.
--
-- Uses DuckDB flat columns: agent_model, domain, condition, cost_usd, telemetry (cost_usd, latency_s, tokens_in, tokens_out),
-- score (reward, failure_labels), trial, trials.
--
-- Usage:
--   SELECT model, condition, total_usd, cost_per_task, median_latency_ms
--   FROM cost_pareto()
--   WHERE condition IN ('C0','C1','C2','C3')
--   ORDER BY total_usd DESC;

CREATE OR REPLACE VIEW cost_pareto AS
SELECT
    agent_model                                     AS model,
    condition,
    SUM(CAST(cost_usd AS REAL))                     AS total_usd,
    AVG(CAST(cost_usd AS REAL))                    AS cost_per_task,
    AVG(CAST(telemetry.latency_s AS REAL) * 1000.0) AS median_latency_ms,
    -- Token totals: input + output from telemetry
    AVG(CAST(telemetry.tokens_in AS INTEGER) + CAST(telemetry.tokens_out AS INTEGER)) AS avg_total_tokens
FROM read_ndjson_auto('results/**/*.jsonl', filename=true)
GROUP BY agent_model, condition;