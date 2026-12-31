# DY-TRADES — NEXUS-AI

> **Phase 4B remains incomplete.** See `docs/15_phase4b_audit_plan.md`,
> `docs/16_phase4b_progress.md` and `docs/17_phase4b_verification_report.md`.
> The separate historical worker and archive are locally tested, but no
> external provider connection or market prediction performance has been
> verified. Model promotion and live order submission remain disabled.
> Final acceptance remains **BLOCKED** pending independent security review,
> genuine provider acquisition and off-host recovery; see
> `docs/30_execution_ledger.md` for current execution state and evidence,
> `docs/29_phase4b_closure_independent_verification.md` for the prior review,
> `docs/28_phase4b_final_acceptance.md` for the earlier decision, and the
> external runbook in `docs/26`.

> **Phase 4 in progress — paper-only.** Live authorisation and order submission
> are disabled, and automatic model promotion is disabled. Real-provider
> connectivity and predictive accuracy have not been established in this
> sandbox. Older Phase-3 replay-resolution metrics were invalidated; see
> `docs/12_phase4_audit_and_plan.md` and `docs/13_phase4_status_architecture.md`.
> The service is not hardened for public Internet exposure; see
> `docs/14_phase4_deployment.md`.

A modular, multi-asset market-intelligence & trading platform built from the
NEXUS-AI Master Blueprint (`docs/blueprint_source.html`).

**Operating principle:** opportunity-driven, never trade-driven. No trade
quotas — `NO_TRADE` / `INSUFFICIENT_EVIDENCE` with recorded reasons are
first-class outcomes. The internal paper engine runs without a broker;
**live connection, authorization and orders are blocked** in the HTTP service.
Model promotion remains locked.

> Honesty: this environment has no live market feed or MT terminal, so the
> running system uses a clearly-labelled **SYNTHETIC_REPLAY** feed. Prices
> in the dashboard are synthetic replay values, never live quotes. No
> accuracy/profit claim is made — see `docs/03_verification_report.md`.

## Quick start

The core service uses Python 3.11+ standard-library modules. Attestation and
AES-GCM recovery tooling additionally require `cryptography`; the complete
test suite also uses the pinned test-only dependencies and a sandboxed browser.
The test lock below targets Linux x86-64/Python 3.11.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r tests/ci/requirements.txt
bash scripts/provision_browser.sh      # pinned Chromium + test-only deps (playwright-core, jsdom)
# Set NODE_PATH to tests/ci/node_modules and DY_TEST_CHROMIUM to sandboxed Chrome.
make validate PYTHON=.venv/bin/python        # static checks and regression
python3 scripts/run_demo.py                  # Phase-1 vertical-slice demo
python3 -m nexus_ai.server                  # loopback only, default port 8000
python3 scripts/backup.py                   # ledger backup + audit export
```

The browser gate is reproducible: `scripts/provision_browser.sh` downloads the
pinned `@sparticuz/chromium@158.0.1` binary (Chromium 158.0.8127.0), verifies
its size and version, installs the required system shared libraries with sudo,
installs the lockfile-pinned browser test dependencies (`playwright-core` 1.57.0,
jsdom 31.3.x) and links the host `node` into `.venv/bin` so the acceptance runner's
controlled PATH finds it. It fails closed on any verification failure and never
disables the browser sandbox or web security.

There is no root npm project or frontend bundler: the static browser assets are
served directly. `make check` validates Python syntax, JavaScript syntax and the
web manifest; it is not a production build or a substitute for browser tests.
The Phase 4B evaluator also requires Semgrep 1.141.0 in `.venv/semgrep`,
installed from `tests/ci/semgrep-requirements.txt`, and `DY_SEMGREP_RULES` set
to an absolute checkout of `semgrep/semgrep-rules` at
`8eb1ac1eaf0926a8b0434a68552f74edcda40db4`. The evaluator uses that fixed
scanner path, and verifies selected rule contents, expected source coverage,
scanner version, errors and exit status. Missing or altered rules, incomplete
coverage or findings fail the security gate; they are never silently skipped.
The environment must protect the checkout and installed tools from modification;
these local checks do not attest a compromised host.

### External evidence intake and encrypted local snapshots

`nexus_ai.attestations` verifies an Ed25519 signature against a separately
pinned signer/category policy, a caller-issued 32-byte nonce, exact commit and
artifact SHA-256, a bounded validity interval and a persistent replay database.
The signed payload schema is `dy-attestation@1`; its exact fields and canonical
JSON encoding are defined in that module. The policy maps signer IDs to raw
base64-encoded Ed25519 public keys and category lists; it must be provisioned
independently, not supplied by the person submitting the evidence. Keep the
policy, evidence, envelope and replay DB in private owner-only files in private
absolute directories. Invoke `scripts/phase4b_acceptance.py` with all of
`--attestation`, `--attestation-policy`, `--attestation-evidence`,
`--attestation-nonce` and `--attestation-replay-db` for diagnostic intake.
It reports `SIGNATURE_VERIFIED_ONLY` and never marks a gate passed: the current
command uses the untrusted local wall clock and cannot independently establish
the signer's authority, source independence or truth of the evidence. The
nonce must be generated afresh with a cryptographic RNG and tracked through an
independent channel; a writable or rolled-back replay database is not trusted.

`scripts/encrypted_paper_recovery.py` encrypts a verified, quiescent paper
snapshot with AES-256-GCM (maximum 32 MiB). For example, in staging, run its
`encrypt` subcommand with source, new destination and `--key-file`, then its
`decrypt` subcommand with ciphertext, new destination, that key file and
`--sha256` from an independently protected source. The key file must contain
exactly 32 random bytes and be private; manage its generation, custody and
transfer separately. Restore verifies the authentication tag, expected digest,
SQLite integrity and paper journal before no-overwrite publication. A hard kill
can leave an owner-only plaintext temporary file; cleanup requires an operator.
The `rotate` subcommand takes `--old-key-file`, `--new-key-file` and `--sha256`;
it validates the old ciphertext and paper journal, then writes a new encrypted
version without replacing the old one. It rejects identical key material. Key
revocation and retention of older versions are operator responsibilities.
Local encryption or a synthetic restore does not prove separately controlled
storage, independent key custody, isolated restore, or Phase 4B acceptance.

After an exact-commit acceptance run and Semgrep scan, use
`python scripts/security_review_package.py --evidence-dir <private-directory>
--output <private-directory>/review.zip` to prepare the tracked source, scan
reports, regression log, review scope and hash manifest. The evidence directory
must contain `acceptance.json`, `unittest.log`, `bandit.json` and `semgrep.json`.
The command rejects dirty checkouts, wrong commits and mismatched regression,
Bandit or Semgrep hashes; it requires private directories and will not overwrite a package. The
package is unsigned operator-created review material, not an independent review
or trusted evidence. The recipient must independently verify the Git tree,
scanner results, identities and substantive claims.

Protected API routes require distinct reader/operator token files; with no
credentials configured they fail closed. The local development dashboard accepts
a reader or operator token into page memory, clears its input, and never stores it
in browser storage. Lock or close the page after use. Staging does not serve the
dashboard. Do not expose the server to the Internet; it is not production-ready.
See `docs/04_handoff_iphone.md` and `docs/27_phase4b_dashboard_security.md`.

## What’s implemented (Milestone 1 vertical slice)

| Blueprint component | Where |
|---|---|
| Instrument master (FX/ETF/crypto/futures/bond, tick/lot/multiplier/margin) | `nexus_ai/instruments.py` |
| Data validation (stale/crossed/duplicate/gap/spread), replay + CSV feeds, Binance adapter interface | `nexus_ai/market_data.py` |
| Point-in-time features (no lookahead) | `nexus_ai/features.py` |
| Research packet + independent challenger | `nexus_ai/research.py` |
| Decision gates / NO_TRADE state machine | `nexus_ai/decision.py` |
| Deterministic risk gate + emergency stop | `nexus_ai/risk.py` |
| Internal paper engine (cohorts, spread/slippage/fees/partial fills, futures margin, idempotency) | `nexus_ai/paper.py` |
| Leakage-safe walk-forward lab (next-bar execution, purge+embargo, costs) | `nexus_ai/backtest.py` |
| Separate metrics (accuracy/calibration/coverage/P&L with intervals) | `nexus_ai/metrics.py` |
| Persistent ledgers + append-only audit (Supabase Postgres, outbox-local fallback) | `nexus_ai/store.py` |
| Model registry (promotion gate + rollback) | `nexus_ai/registry.py` |
| Legacy broker adapter code (live HTTP connection, authorization and orders blocked) | `nexus_ai/brokers.py`, `nexus_ai/execution.py` |
| iPhone PWA control centre + JSON API | `nexus_ai/server.py`, `static/` |

## Live trading remains disabled

No broker connection, authorization or live order endpoint is available in the
current paper-only HTTP service. Historical broker documentation is not an
instruction to enable live trading.

## Phase 2 additions

- **20-instrument universe** across 11 asset classes (FX, crypto incl. perp
  with funding, equities, ETFs, index, metals, energy, agri, futures, bonds,
  options) with sessions/settlement/margin/eligibility discovery.
- **Real-data adapters** (`real_data.py`): Binance public REST, Stooq, Cboe
  delayed options, FRED/ALFRED, SEC EDGAR — with provider health, circuit-
  breaker failover to labelled replay, quality (missing/outlier/dup) and
  price-reconciliation reports. In this sandbox providers report DOWN honestly.
- **8 research disciplines** (`intelligence.py`) + regime classification +
  **11-gate verification** (`verification.py`) with adversarial veto.
- **Portfolio intelligence** (exposures, correlations, stress, margin, fit gate).
- **Paper upgrades**: stop/stop-limit, latency, market impact, funding,
  financing, expiry force-close.
- **Strategy lab** (sensitivity, regime splits, cost stress, benchmark, drift),
  **prediction tracking with resolution** (accuracy/calibration/Brier/log-loss/selection rates).
- Dashboard: Market Explorer, verification cycle, Portfolio, Predictions,
  Data Centre, Strategy Lab. API rate limiting + security headers.

## Phase 3 additions

- **Data infrastructure:** per-asset provider routing, LIVE/DELAYED/HISTORICAL/
  CACHED/SYNTHETIC classification, fetch-latency measurement, timestamp
  verification, dataset lineage hashing, persisted observation ledger.
- **Research upgrades:** every discipline reports confidence + limitations;
  support/resistance & breakouts, EWMA vol forecast, anomaly detection,
  correlation-breakdown, Amihud liquidity & abnormal-activity flags, news
  event classification, sentiment reliability, macro transmission, regime transitions.
- **Model intelligence:** ECE calibration, Bayesian posterior updating,
  empirical leakage audit, regime performance, error analysis, and a strict
  promotion gate (OOS n, ECE, base-rate benchmark, leakage record).
- **Advanced portfolio:** correlation clusters, VaR/Expected Shortfall,
  days-to-liquidate, margin-call stress, risk attribution.
- **Strategy discovery:** momentum/mean-reversion/breakout families,
  hypothesis generation incl. cross-asset lead-lag, overfitting reports,
  failed experiments retained.
- Dashboard: Live Data Monitoring, Research Intelligence, Model Performance,
  Portfolio Risk, Strategy Discovery.

## Docs

- `docs/01_research_report.md` — engine/data/broker comparison, costs, sources (A)
- `docs/02_technical_specification.md` — architecture, contracts, live flow (B)
- `docs/03_verification_report.md` — what actually ran, results, limitations (D)
- `docs/04_handoff_iphone.md` — iPhone operation + MT4/MT5 live setup (E)
- `docs/05_phase2_audit.md` — full Phase-1 audit before Phase-2 build
- `docs/06_phase2_research.md` — provider/engine/licence research update
- `docs/07_phase2_architecture.md` — updated architecture + new API
- `docs/08_phase2_verification_and_security.md` — Phase-2 verification, security, limitations
- `docs/09_phase3_audit.md` — Phase-3 audit of Phase 2
- `docs/10_phase3_architecture.md` — Phase-3 increments, contracts, research notes
- `docs/11_phase3_verification.md` — Phase-3 verification results & limitations
- `docs/adr/` — architecture decision records

## API (selected)

`GET /api/health` · `GET /api/state` · `POST /api/cycle` · `POST /api/backtest`
· `POST /api/kill-switch` · archive status/prediction routes. Development health
and static files are loopback-only and public; other GETs require a reader or
operator token, and POSTs require an operator token. Staging further restricts
the route list and requires credentials for all allowed routes. Configure
`NEXUS_STAGING_READER_TOKEN_FILE` and `NEXUS_STAGING_OPERATOR_TOKEN_FILE` as
separate owner-only token files. `NEXUS_API_TOKEN` no longer grants access.
Never expose this HTTP server publicly; production mode is not implemented.
