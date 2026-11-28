# Quickstart

```bash
pip install -e ".[dev]"
banglatau oracle --all
banglatau run --domain mfs --condition C2 --agent mock/perfect --user mock/user --trials 1 --dry-run
banglatau leaderboard build
```

See the README for the full condition matrix and metrics.
