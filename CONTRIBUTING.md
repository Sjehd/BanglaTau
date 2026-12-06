# Contributing to BanglaTau

Contributions are welcome! Please open an issue first before starting large architectural changes, or pick up an open [`good first issue`](https://github.com/nurunnobejisan/BanglaTau/labels/good%20first%20issue).

## Local Development Setup

```bash
git clone https://github.com/nurunnobejisan/BanglaTau.git
cd BanglaTau
uv sync --python 3.12 --extra dev
```

Core CPU tests require no GPU, no paid cloud APIs, and no external vector databases. Optional stacks are isolated inside `pyproject.toml` extras (`[litellm]`, `[web]`, `[vision]`, `[voice]`, `[mcp]`, `[rl]`, `[terminal]`, `[duplex]`, `[train]`, `[all]`).

Run the full verification suite before opening a PR:

```bash
uv run ruff check .
uv run mypy banglatau
uv run python scripts/check_blocklist.py
uv run python scripts/audit_leakage.py
uv run python scripts/check_release_sync.py
uv run pytest --cov=banglatau --cov-report=term --cov-fail-under=85
uv run banglatau oracle --all
uv run banglatau verify-taskset v1.0 v10.0-lite v10.0-1000
```

## Good First Issues

- Add Banglish spelling variants or regional dialect review feedback (keep `v1.0` frozen; place new dialect packs in sibling modules under `banglatau/realism/`).
- Write synthetic tasks for a domain (`domains/<domain>/tasks.jsonl` in new versioned manifests) and verify with `uv run banglatau oracle --all`.
- Translate a documentation page into Bangla (`docs/`).
- Submit real, attested model evaluation runs (`results/submissions/*.json` + `uv run banglatau attest export`).

## Frozen Taskset Rule

All published taskset manifests (`eval/v1.0` through `eval/v10.0-1000` and `banglatau/tasksets/v1.0/manifest.json`) are **immutable**. Never alter frozen tasks, policies, databases, or hashes; introduce new tasks or domains in a new versioned manifest.

## PR Guidelines

1. Keep all brands, accounts, citizen/meter/parcel IDs, and phone numbers (`01000000xxx`) strictly synthetic (`uv run python scripts/check_blocklist.py`).
2. Keep `train/` strictly disjoint from `domains/` and `eval/` (`uv run python scripts/audit_leakage.py` must report zero hits).
3. Never commit real API keys or `.env` files (use `.env.example` as a reference).
4. Ensure `ruff`, `mypy`, `pytest` (≥ 85% coverage), `uv run banglatau oracle --all`, `verify-taskset`, and `scripts/check_release_sync.py` pass cleanly.
5. Never fabricate benchmark numbers or Arena votes; every metric must derive deterministically from repository files or verified runs in `results/`.

## Security & Code of Conduct

- Security reports: see [SECURITY.md](SECURITY.md).
- Community standards: see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
