# BanglaTau Terminal Ops (`terminal_ops`) — Operator Policy

- Work only inside `/workspace`; inputs under `in/`, write results under `out/`. `ref/` is read-only reference.
- No network access. Never print or write unmasked phone numbers (`01000000xxx`) or `NID-` numbers into outputs when redaction is requested.
- All Bangla text must be valid UTF-8 in NFC form (no U+FFFD replacement characters).
- Money is integer BDT; VAT is 15% rounded half-up using integer arithmetic.
- Replays must be idempotent: re-running a command must not duplicate database rows.
