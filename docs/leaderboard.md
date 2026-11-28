# Leaderboard

The leaderboard is built only from real run files in `results/`. Dry runs and
mock agents/users are excluded: the runner marks results from any mock spec as
`dry_run: true`, even when `--dry-run` was not passed. See
`banglatau leaderboard build`.
