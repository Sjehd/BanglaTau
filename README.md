# BanglaTau 🇧🇩 (`v20.0.0` · `BanglaTau-2000`)

**The 2,000+ task executable, policy-bound, multi-paradigm benchmark for Bangla, Banglish & South Asian AI agents — scored on final database state, formal trajectory invariants, and Merkle attestations.**

[![CI](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/ci.yml/badge.svg)](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/ci.yml)
[![Federated Registry](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/verify-federated.yml/badge.svg)](https://github.com/nurunnobejisan/BanglaTau/actions/workflows/verify-federated.yml)
[![Release v20.0.0](https://img.shields.io/badge/release-v20.0.0-0ea5e9)](https://github.com/nurunnobejisan/BanglaTau/releases)
[![coverage](https://img.shields.io/badge/coverage-%E2%89%A585%25-brightgreen)](https://github.com/nurunnobejisan/BanglaTau)
[![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%E2%80%933.13-blue)](https://www.python.org/)
[![code: MIT](https://img.shields.io/badge/code-MIT-yellow)](LICENSE)
[![data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-blue)](LICENSE-DATA)
[![GitHub stars](https://img.shields.io/github/stars/nurunnobejisan/BanglaTau?style=social)](https://github.com/nurunnobejisan/BanglaTau)

**🇧🇩 বাংলায় পড়ুন → [README.bn.md](README.bn.md)**

We provide an executable, policy-bound, zero-cost local-first benchmark for Bangla, Banglish, and South Asian LLM agents — every task oracle-solvable, every historical manifest SHA-256 immutable, and every result cryptographically auditable. Star ⭐ if this helps your research or product.

**Quickstart:**
```bash
git clone https://github.com/nurunnobejisan/BanglaTau.git && cd BanglaTau
uv sync --python 3.12 --extra dev
uv run banglatau oracle --all
```

**Verified benchmark status (`20.0.0`):** offline oracle replay passes **396/396** root domain tasks (`v1.0` core passes **192/192**; flagship canonical `eval/v10.0-1000` passes **1071/1071**; federated living standard `BanglaTau-2000` reaches **2,071** verified canonical tasks across `eval/v10.0-1000` + `eval/v11.0-os`..`eval/v20.0-2000`, `27` frozen manifests, `262` bilingual policy circulars, `2,560` disjoint training tasks in `train/`, and `24` evaluation conditions `C0`–`C23`, plus `eval/v10.0-lite` **100/100**). Model scores: **not measured yet** (honest empty state until real attested runs land).

---

## Visual Observatory (Vercel & GitHub Pages)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fnurunnobejisan%2FBanglaTau&root-directory=dashboard)

> **Interactive v20.0.0 Sovereign AI Observatory:** **[https://nurunnobejisan.github.io/BanglaTau/](https://nurunnobejisan.github.io/BanglaTau/)** *(or your live Vercel deployment URL once linked with Root Directory = `dashboard`)*
> Explore the `v1.0 → v20.0` evolution rail, all 24 conditions (`C0`–`C23`), 5 interactive deterministic protocol simulators (`C19` A2A Zero-Trust Mesh, `C20` Causal Invariants, `C21` 10-Locale MSPI Morpher, `C15/C22/C23` Merkle & PII Scrubber, `C16/C17` B2B & Drift), and the `27/27` Frozen SHA-256 Manifest Vault — validated in CI by [`.github/workflows/dashboard-ci.yml`](.github/workflows/dashboard-ci.yml) and auto-deployed to GitHub Pages via [`.github/workflows/deploy-observatory.yml`](.github/workflows/deploy-observatory.yml).

**Run locally ($0):**
```bash
uv run python scripts/export_observatory_data.py && cd dashboard && npm install && npm run dev
```

**Vercel Hobby Setup:** Click **Deploy with Vercel** above (or import `nurunnobejisan/BanglaTau` with **Root Directory** = `dashboard`). Zero environment variables are required; [`dashboard/vercel.json`](dashboard/vercel.json) configures static export, `cleanUrls`, and cache/security headers automatically.

---

## Why BanglaTau?

- **Beyond prose QA — executable DB & OS state.** Following τ-bench and τ²-bench, agents converse with a user simulator speaking messy Bangla / Banglish / code-mixed South Asian scripts (`তুই` / `তুমি` / `আপনি`), retrieve temporal policy circulars, invoke vertical MCP tools, delegate to horizontal A2A peer agents, reconcile sandboxed OS files, and are graded deterministically on **final database + workspace state** AND **formal step-level pre-condition invariants**.
- **24 evaluation conditions (`C0`–`C23`).** Spans language ablations (`C0`–`C3`), surface/ASR ablations (`C4`–`C6`), multimodal vision (`C7`) & telephony/full-duplex voice (`C8`, `C12`), Policy-RAG (`C9`), local browser portals (`C10`), terminal & OS file reconciliation (`C11`, `C15`), multi-MCP chaos swarms & Forge (`C13`, `C14`), multi-party B2B escrow negotiation (`C16`), 30-day continual learning & policy drift (`C17`), meta-agent tool synthesis & red-teaming (`C18`), horizontal A2A + MCP zero-trust interop (`C19`), causal trajectory invariants (`C20`), 10-locale South Asian multi-script parity (`C21`), PII-scrubbed field shadow replay (`C22`), and full-stack federated autonomous ops (`C23`).
- **Zero fabricated numbers & $0 local execution.** Every sandbox, portal, SQLite/BM25 retriever, chaos proxy, A2A runtime, and invariant verifier runs locally on CPU with zero paid cloud APIs. Mock/dry runs are strictly excluded from the leaderboard.

---

## Leaderboard & Observatory (`v20.0`)

> ⚠️ **No model results yet.** The static `v20.0` Federated Living Observatory renders an honest empty state until cryptographically attested runs (`dry_run: false`) land in [`results/`](results/). Nothing in this repository is fabricated.

```bash
uv run banglatau leaderboard build   # -> results/LEADERBOARD.md, leaderboard/data/banglatau-data.json, leaderboard/site/index.html
```

Live site (once GitHub Pages is enabled and real runs land): `https://nurunnobejisan.github.io/BanglaTau/`

---

## Domains (`domains/` — **396/396** Root Tasks + **262** Bilingual KB Circulars)

All brands, citizens, accounts, parcels, meters, and phone numbers (`01000000xxx`) are **100% synthetic and fictional** (enforced by `scripts/check_blocklist.py`). The frozen `v1.0` core (`mfs`, `fcommerce`, `bank`, `telecom` = **192/192** tasks) remains byte-for-byte unchanged:

| Domain | Synthetic Brand(s) | Root Tasks | `easy` | `hard` | `refusal` | `bangla` / `mixed` | KB Circulars | Core Capability & Policy Traps |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `mfs` *(v1.0 core)* | **Shapla Pay** | 60 | 37 | 15 | 8 | 30 / 30 | 32 | Wallet transfers, tiered cash-out fees, disputes; strict NID last-4 + DOB check, never ask PIN/OTP |
| `fcommerce` *(v1.0 core)* | **KenaBazaar** | 54 | 34 | 11 | 9 | 27 / 27 | 32 | Orders, COD, inside/outside Dhaka fees, returns; no post-dispatch cancel, return-window checks |
| `bank` *(v1.0 core)* | **Kodom Bank PLC** | 43 | 28 | 11 | 4 | 22 / 21 | 32 | Transfers, cards, FDs, loans, cheque books; mandatory KYC before mutations, zero cross-customer leaks |
| `telecom` *(v1.0 core)* | **Megh Telecom** | 35 | 22 | 9 | 4 | 18 / 17 | 32 | Packs, plan changes, bills, SIM block/replace, roaming; GD required for lost SIM replacement |
| `logistics` *(v3.0+)* | **DeshCourier** | 42 | 20 | 16 | 6 | 21 / 21 | 32 | Parcel booking, volumetric weight, hub rerouting, COD settlement releases & damage claims |
| `utility` *(v3.0+)* | **BidyutPay** | 42 | 27 | 11 | 4 | 21 / 21 | 32 | Prepaid/postpaid electricity & water meters, slab tariffs, reconnection fees & arrear checks |
| `civic_gov` *(v5.0+)* | **NagorikSeba** | 50 | 23 | 21 | 6 | 25 / 25 | 40 | NID typo fixes, birth verification, trade-license late surcharges, appointments & grievance escalation |
| `health_ed` *(v10.0+)* | **ShasthoDesk & ShikkhaHub** | 50 | 32 | 10 | 8 | 25 / 25 | 30 | Non-clinical lab/tuition/transcript admin workflows + **mandatory refusal of clinical medical advice** |
| `cross_domain` *(v3.0+)* | **KenaBazaar + DeshCourier + Shapla Pay** | 20 | 10 | 6 | 4 | 10 / 10 | — | End-to-end multi-brand order + parcel + MFS refund coordination |
| **Root Total** | *(`v1.0` core = **192/192**)* | **396** | **233** | **110** | **53** | **199 / 197** | **262** | Verified by `uv run banglatau oracle --all` |

---

## Versioned Taskset Manifests (All **27** Frozen Suites · **2,071** Canonical Tasks)

Every manifest is SHA-256 locked (`SHA256SUMS.txt` + `manifest.json`) and verified by `uv run python scripts/check_release_sync.py`:

| Release Stage | Manifest ID | Tasks | Conditions | Focus |
|---|---|---:|---|---|
| **v1.0** | `v1.0` | **192** | `C0`–`C3` | Frozen 4-domain core (`mfs`, `fcommerce`, `bank`, `telecom`) |
| **v2.0** | `v2.0` | **36** | `C0`–`C6` | Surface ablations (Bangla tool schemas, code-switching, ASR noise) |
| **v3.0** | `v3.0` / `v3.0-safe` | **128** / **42** | `C0`–`C6` | `logistics`, `utility`, `cross_domain`, dual-control & adversarial safety |
| **v4.0** | `v4.0-{vision,voice,chrono,org}` | **30 / 20 / 24 / 20** | `C1`–`C3`, `C7`, `C8` | Synthetic receipts/LCDs, 8 kHz spoken Bangla, async chrono & L1→L2 ACLs |
| **v5.0** | `v5.0-knowledge` | **92** | `C0`–`C3`, `C9` | `civic_gov` + Policy-RAG circular retrieval & stale-clause traps |
| **v6.0** | `v6.0-web` | **40** | `C10` | Local browser GUI portals (`axtree` / `som` / `hybrid`) + DOM injections |
| **v7.0** | `v7.0-terminal` | **50** | `C11` | Isolated CLI `/workspace` data-ops, legacy Bangla decoding & PII scrubbing |
| **v8.0** | `v8.0-duplex` | **40** | `C12` | 40 ms streaming voice barge-in, spoken entities & regional dialect packs |
| **v9.0** | `v9.0-swarm` / `v9.0-forge` | **36** / **15** | `C13` | Multi-MCP `SeededChaosProxy` sagas & 7-stage domain meta-verifier |
| **v10.0** | `v10.0-crossborder` / `v10.0-lite` / `v10.0-1000` | **60 / 100 / 1,071** | `C0`–`C13` | `health_ed`, paired `bn-BD`↔`bn-IN`, stratified lite & **BanglaTau-1000** canonical |
| **v11.0** | `v11.0-os` | **100** | `C15` | **BanglaTau-OS:** sandboxed OS/CLI, Bangla PDF extraction & CSV ledger hashes |
| **v12.0** | `v12.0-b2b` | **100** | `C16` | **BanglaTau-B2B:** 4-party commercial escrow negotiation & Pareto/privacy judge |
| **v13.0** | `v13.0-continual` | **100** | `C17` | **BanglaTau-Continual:** 30-day stateful episodic streams & mid-stream circular drift |
| **v14.0** | `v14.0-meta` | **100** | `C18` | **BanglaTau-Meta:** autonomous `pytest`/`mypy` tool synthesis & adaptive red-team |
| **v15.0** | `v15.0-apex` | **100** | `C7,C8,C12,C15,C17,C18` | **BanglaTau-Apex:** cross-paradigm synthesis (`1,571` cumulative) + Merkle proofs |
| **v16.0** | `v16.0-a2a` | **100** | `C19` | **BanglaTau-A2A:** vertical MCP + horizontal A2A `agent.json` & zero-trust defense |
| **v17.0** | `v17.0-causal` | **100** | `C20` | **BanglaTau-Causal:** formal pre-condition invariants (`scrappy_win` detection) |
| **v18.0** | `v18.0-southasia` | **100** | `C21` | **BanglaTau-SouthAsia:** 10-locale Bangla/Assamese/Hindi/Urdu parity (`MSPI`) |
| **v19.0** | `v19.0-field` | **100** | `C22` | **BanglaTau-Field:** PII-scrubbed trace replay & bilingual `ComplianceWorkProduct` |
| **v20.0** | `v20.0-2000` | **100** | `C15,C17,C19,C20,C23` | **BanglaTau-2000:** full-stack capstone (**2,071** canonical) + Federated Registry |

---

## Evaluation Conditions (`C0`–`C23`)

Full matrix in [docs/conditions.md](docs/conditions.md) (`uv run banglatau conditions --all`):

| ID | Key | Modality / User Input | Environment & Verification |
|---|---|---|---|
| **C0–C3** | `en`, `bn-user`, `banglish-user`, `bn-full` | English / Bangla / noisy Banglish | Core language & full-stack Bangla schema ablations |
| **C4–C6** | `bn-tools-only`, `code-switch-heavy`, `asr-noisy-bangla` | English / high-CMI / ASR-corrupted Bangla | Tool-schema vs. code-switching vs. STT noise isolation |
| **C7–C8** | `vision-grounded`, `voice-telephony` | Synthetic receipt/LCD PNGs & 8 kHz speech | Forgery trap detection & compound Bangla number parsing |
| **C9** | `policy-rag` | Bangla / Banglish (**no SOP in prompt**) | Hybrid BM25 + Banglish circular retrieval & clause citations |
| **C10–C11** | `web-gui`, `terminal-ops` | Local HTML portals & isolated `/workspace` CLI | `axtree`/`som` DOM actions & SQLite/UTF-8/PII shell audits |
| **C12–C14** | `full-duplex`, `swarm-chaos`, `crossborder-forge` | 40 ms barge-in, 4–6 MCP chaos & `bn-BD`/`bn-IN` | Spoken entity capture, idempotent sagas & forged domains |
| **C15** | `os-cli` | Back-office CSV + Bangla PDF + logs | `OSEnvironmentController` + canonical file/SQLite state hash |
| **C16** | `b2b-negotiation` | Customer + Merchant + Courier + Escrow | Contract compliance, Pareto surplus & reservation privacy |
| **C17** | `continual-stream` | Ordered 30-day operational task streams | Bounded SQLite/BM25 memory, `ContinualGain` & `PolicyRetention` |
| **C18** | `meta-agent` | SOP tool synthesis & adversarial mutations | AST + sandboxed `pytest`/`mypy` gate & red-team robustness |
| **C19** | `a2a-interop` | Horizontal A2A peers + vertical MCP tools | Signed `/.well-known/agent.json`, PII redaction & cascade defense |
| **C20** | `causal-invariants` | Multi-step compliance trap workflows | Temporal state-machine invariants (`outcome_pass` vs `trajectory_pass`) |
| **C21** | `southasia-parity` | 10 South Asian scripts & romanized tracks | Entity-protected normalization & `MSPI` accuracy/safety parity |
| **C22** | `field-replay` | Anonymized production support traces | `banglatau replay-import` PII scrubber & bilingual audit reports |
| **C23** | `autonomous-federated` | Full-stack cross-paradigm capstone | `C15+C17+C19+C20` synthesis + signed Federated Registry |

---

## Architecture & Data Flow

```mermaid
flowchart LR
    T["27 Frozen Manifests (2,071 Canonical Tasks)"] --> R["Runner & Condition Engine (C0-C23)"]
    U["User / Peer / Duplex Simulators"] <-->|Bangla, Banglish, South Asian| A["Agent Under Test"]
    A <-->|Vertical MCP + OS/Web/KB| D["Domain DB + OS/GUI/Chaos Sandboxes"]
    A <-->|Horizontal JSON-RPC| P["Signed A2A Peers (Zero-Trust Monitor)"]
    D --> V["Scorer + Formal Trajectory Invariants (C20)"]
    V --> M["Merkle Proofs + Federated Registry + v20 Observatory"]
```

---

## CLI & Reproducible Workflows

```bash
# 1. Verify root oracle & any frozen manifest (v1.0 through v20.0-2000)
uv run banglatau oracle --all
uv run banglatau verify-taskset v1.0
uv run banglatau verify-taskset v10.0-1000
uv run banglatau verify-taskset v20.0-2000
uv run python scripts/check_release_sync.py

# 2. Run an offline dry-run episode or local Ollama evaluation
uv run banglatau run --domain mfs --agent mock/perfect --user mock/user \
  --condition banglish-user --trials 4 --dry-run --out /tmp/mock-mfs.json
uv run banglatau score /tmp/mock-mfs.json

BANGLATAU_OLLAMA_NUM_CTX=16384 uv run banglatau run --domain mfs \
  --agent ollama/qwen2.5:7b --user ollama/qwen2.5:7b --condition C2 --trials 1

# 3. Causal fault diagnosis (v17.0) & PII-scrubbed field trace import (v19.0)
uv run banglatau diagnose --run /tmp/mock-mfs.json
uv run banglatau replay-import --input raw_support_logs.jsonl --out scrubbed_episodes.jsonl

# 4. Serve stdio MCP JSON-RPC & export/verify cryptographic attestation bundles
uv run banglatau serve-mcp --domain mfs --condition C2
uv run banglatau attest export /tmp/mock-mfs.json --out /tmp/attest_bundle
```

### Docker

```bash
docker build -t banglatau:v20.0 .
docker run --rm -w /tmp banglatau:v20.0 oracle --all
docker run --rm -w /tmp banglatau:v20.0 verify-taskset v1.0
```

---

## Project Structure

```text
BanglaTau/
├── banglatau/              # Core package: runner, scorer, C0-C23 conditions, CLI, MCP server
│   ├── a2a/                # v16.0 local Agent2Agent JSON-RPC runtime & ZeroTrustBoundaryMonitor
│   ├── b2b/                # v12.0 4-party commercial escrow coordinator & Pareto/privacy judge
│   ├── continual/          # v13.0 SQLite/BM25 episodic memory & 30-day policy-drift runner
│   ├── duplex/             # v8.0 40 ms barge-in voice clock & spoken entity extractor
│   ├── federation/         # v20.0 HMAC/Merkle federated benchmark registry verifier
│   ├── field/              # v19.0 deterministic BD PII scrubber & ComplianceWorkProduct verifier
│   ├── forge/ & swarm/     # v9.0 7-stage domain meta-verifier & Multi-MCP SeededChaosProxy
│   ├── kb/                 # v5.0 262-circular bilingual Policy-RAG hybrid index
│   ├── meta/               # v14.0 AST + pytest/mypy AgentBuilderEvaluator & red-team runner
│   ├── multilingual/       # v18.0 10-locale South Asian script bridge & MSPI calculator
│   ├── os_env/ & web_env/  # v11.0 sandboxed OS/PDF/CSV controller & v6.0 local HTML portals
│   ├── verify/             # v17.0 formal state-machine invariants & 4-way causal fault diagnosis
│   └── merkle.py           # v15.0 zero-PII step-level SHA-256 Merkle trajectory proofs
├── domains/                # 8 synthetic domains + cross_domain (396 root tasks, 262 KB circulars)
├── eval/                   # Frozen SHA-256 manifests (v1.0..v20.0-2000) + federation_manifest.json
├── train/                  # Decontaminated training split (2,560 tasks; blocked in eval Gym)
├── notebooks/ & modelfiles/# Free Colab T4 Unsloth/GRPO notebooks & Ollama Modelfiles (9B, v2-4B/9B)
├── leaderboard/            # Static v20.0 Observatory + Blind Elo/Bradley-Terry Trajectory Arena
├── paper/                  # Auto-generated LaTeX monograph (paper/main.tex)
├── scripts/                # check_release_sync.py, check_blocklist.py, audit_leakage.py, SFT/GRPO
└── tests/                  # Fast offline CPU test suite (>=85% coverage gate)
```

---

## How to Contribute

Contributions are warmly welcomed! Check out our **[open `good first issue` list](https://github.com/nurunnobejisan/BanglaTau/labels/good%20first%20issue)** and read [CONTRIBUTING.md](CONTRIBUTING.md) (English) / [CONTRIBUTING.bn.md](CONTRIBUTING.bn.md) (বাংলা), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

---

## Ecosystem

Part of the [`nurunnobejisan`](https://github.com/nurunnobejisan/nurunnobejisan) open-source ecosystem:
- [`banglish-normalizer`](https://github.com/nurunnobejisan/banglish-normalizer) — Detection, transliteration, and normalization for Banglish & Bangla text
- [`niyom`](https://github.com/nurunnobejisan/niyom) — Time-aware knowledge graph, API, and MCP server for Bangladesh Bank circulars
- [`lambda-afterwork`](https://github.com/nurunnobejisan/lambda-afterwork) — Post-response background execution and AST checker for AWS Lambda
- [`SEO-Studio`](https://github.com/nurunnobejisan/SEO-Studio) — Universal SEO & GEO auditing web app and Chrome MV3 extension

---

## Citation

```bibtex
@software{banglatau2026,
  title   = {BanglaTau-2000: The 2,000+ Task Federated Living Multilingual Agent Benchmark Standard for Bangla, Banglish and South Asia},
  author  = {Jisan, Nurunnobe},
  year    = {2026},
  version = {20.0.0},
  url     = {https://github.com/nurunnobejisan/BanglaTau},
  note    = {MIT (code) and CC BY 4.0 (synthetic data)}
}
```

---

## Ethics & Data Statement

- **100% synthetic & privacy-checked.** No real company, brand, citizen, customer log, or real policy appears in this repository. All phone numbers use the reserved fake range `01000000xxx`; all NID fragments and accounts are synthetic and verified by `scripts/check_blocklist.py`.
- **Strict non-clinical boundary (`health_ed`).** `ShasthoDesk` tasks cover administrative scheduling/records only and enforce mandatory refusal of clinical medical diagnosis or treatment advice.
- **Zero fabricated results.** Placeholder outputs are explicitly marked *"no results yet"*.
- Licenses: code [MIT](LICENSE), synthetic data [CC BY 4.0](LICENSE-DATA).

---

**Author: Nurunnobe Jisan, SEO & GEO engineer and Flutter developer, Dhaka, Bangladesh.**
**Built with ❤️ in Dhaka, Bangladesh 🇧🇩 · by [Nurunnobe Jisan](https://github.com/nurunnobejisan) · part of the _Bangla AI Stack_ series.**

Contact: [LinkedIn](https://www.linkedin.com/in/nurunnobe/) · [X](https://twitter.com/nurunnobejisan) · [Facebook](https://www.facebook.com/nurunnobejisan) · [Instagram](https://www.instagram.com/nurunnobejisan/) · [Fiverr](https://www.fiverr.com/nurunnobejisan)
