# Security Policy

## Supported Versions

Security fixes and benchmark-integrity patches are provided on the latest release branch and `main`:

| Version | Supported |
|---|---|
| `10.0.x` (current flagship) | Yes |
| `5.0.x` – `9.0.x` | Security backports by request |
| `< 5.0.0` (frozen manifests `v1.0`–`v4.0-*`) | Manifests are immutable; runner/harness fixes land on latest |

## Reporting a Vulnerability

**Do not open public GitHub issues for security vulnerabilities.**

Report vulnerabilities privately via GitHub's [Private Vulnerability Reporting](https://github.com/nurunnobejisan/BanglaTau/security/advisories/new) on `nurunnobejisan/BanglaTau`.

Please include:
- A clear description of the vulnerability and affected file/module.
- Minimal reproduction steps or a proof-of-concept test case.
- Potential impact (e.g., sandbox escape, AST verifier bypass, credential leak, or attestation forgery).

### Response Timeline
- **Acknowledgement:** within 72 hours.
- **Triage & fix plan:** within 7 calendar days.
- **Coordinated disclosure:** once a patch is verified and released.

## Security Scope

Areas specifically in scope for BanglaTau:
1. **Sandbox & AST Isolation:** `banglatau/terminal_env/` (`run_shell` isolation), `banglatau/forge/verifier.py` (Stage 2 AST audit), and `banglatau/web_env/` (local ephemeral-port portals).
2. **Attestation & Provenance Integrity:** `banglatau/attest.py` and `.github/workflows/validate-submission.yml` (digest verification and badge assignment).
3. **Train/Eval Decontamination & RL Guardrails:** `banglatau/gym_env.py` (`allow_eval=False`) and `scripts/train/compare_card.py` (`assert_train_only_path`).
4. **Credential & Synthetic-Data Hygiene:** Never commit `.env` files, API keys, or real citizen PII/brands. All synthetic data must pass `uv run python scripts/check_blocklist.py`.
