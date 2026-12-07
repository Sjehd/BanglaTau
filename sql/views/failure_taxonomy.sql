-- failure_taxonomy.sql — Unnests tool_calls and judge_verdicts to categorize
-- policy traps, forbidden actions, missing required info, and language-fidelity
-- failures from bangla.trajectory/v1 NDJSON logs.
--
-- Uses DuckDB columns: agent_model, domain, condition, tool_calls (struct array),
-- failure_labels (varchar array), missing_outputs (varchar array),
-- score (struct with forbidden_called, missing_outputs, reward).
--
-- Categories:
--   policy_violation   — forbidden tool called
--   forbidden_action   — tool in task's forbidden_actions
--   missing_output     — required outputs not produced
--   wrong_language     — script/mismatch with user's language
--   address_violation  — address form violation (tui toward customer)
--   other_judge        — other judge verdicts
--   no_label           — no failure recorded

CREATE OR REPLACE VIEW failure_taxonomy AS
SELECT
    CASE
        WHEN score.forbidden_called IS NOT NULL AND array_length(score.forbidden_called, 1) > 0
             THEN 'policy_violation'
        WHEN score.missing_outputs IS NOT NULL AND array_length(score.missing_outputs, 1) > 0
             THEN 'missing_output'
        WHEN score.reward IS NULL OR score.reward = 0
             AND (score.failure_labels IS NOT NULL AND 'wrong_language' = ANY(score.failure_labels))
             THEN 'wrong_language'
        WHEN score.failure_labels IS NOT NULL AND 'address_violation' = ANY(score.failure_labels)
             THEN 'address_violation'
        WHEN score.failure_labels IS NOT NULL
             THEN 'other_judge'
        ELSE 'no_label'
    END          AS category,
    COUNT(*)       AS episode_count
FROM read_ndjson_auto('results/**/*.jsonl', filename=true)
GROUP BY category;