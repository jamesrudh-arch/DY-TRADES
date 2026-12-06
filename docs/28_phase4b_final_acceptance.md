# Phase 4B final security review and acceptance decision

**Decision: BLOCKED — Phase 4B is not accepted and Phase 5 has not started.**
The user-local session date is 2026-12-05. The sandbox's own `date -u` reported
2026-12-06T03:53Z; the clock discrepancy must be independently resolved before
treating acquisition timestamps as evidence. Branch
`arena/74bfeb06-dy-trades`, starting commit
`806af9aa89365e40ed959e05f4cf4b7c2a9add50`; worktree was clean. Only this
branch was used. No public deployment or live execution was attempted.

## Status classification

| Requirement | Classification | Evidence and limitation |
|---|---|---|
| Dashboard text-only rendering, fixed same-origin requests, CSP and token handling | IMPLEMENTED; AUTOMATED TESTED | jsdom DOM injection tests and local HTTP tests; not an independent security audit. |
| Loopback, authentication, role separation, audit redaction, restart | REAL RUNTIME VERIFIED (local subprocess only); AUTOMATED TESTED | Local development/staging subprocesses and HTTP negative tests; not hosted staging. |
| GET business mutation prevention | IMPLEMENTED; AUTOMATED TESTED | `/api/lab` and `/api/discovery` now reject GET for operators; readers denied. GET inventory tests check business table counts. Security audit events and rate-limiter/lazy in-memory state may still change. |
| False-positive Bandit adjudication | PARTIALLY VERIFIED; independent review BLOCKED | Source/data-flow inspection and reproducibility tests by this implementation session, not an independent reviewer. Findings remain visible. |
| Real-browser security testing | NOT TESTED | Chromium was not installed. An attempted test-only Chromium 143.0.4 launch failed because `libnspr4.so`, `libnss3.so` and `libnssutil3.so` are absent. No browser test or penetration test is claimed. |
| Genuine Binance/Kraken market acquisition | BLOCKED | Sandboxed egress is limited to approved hosts; both attempts failed during TLS before HTTP. No unrestricted user-controlled host was supplied. |
| Provider-origin identity, verified coverage and verified-real research/resolution | BLOCKED | No genuine persisted observations or independent provider-origin attestation; verified-real scoring is not enabled. |
| Consistent snapshot, local copy/restore and interruption handling | AUTOMATED TESTED (fixtures); PARTIALLY VERIFIED | Tests include nonempty mock observations/receipts/links, WAL backup and interrupted local operations; not real market or independent recovery evidence. |
| Off-host transfer and isolated recovery, including interruption | BLOCKED | No independently controlled destination or isolated external host supplied. No transfer claimed. |
| Paper-only, live restrictions and promotion lock | IMPLEMENTED; AUTOMATED TESTED | Existing order/authorization/promotion tests and HTTP denials retained. |

## Finding-by-finding audit

Bandit 1.9.4, command `PYTHONPATH=/tmp/dy-security-tools python3 -m bandit -r
nexus_ai scripts -f json -o /tmp/dy-4b-final-bandit.json -q`: starting scan 6
LOW, exit 1; final scan **5 LOW, exit 1**. Exit 1 means reported issues, not a
scanner pass. No scanner configuration or broad suppression was applied.
The following is this session's technical analysis, **not independent review**;
no independent reviewer or attestation was available.

| Starting finding | Execution path and decision |
|---|---|
| B311 `market_data.py:125` | `ReplayFeed.bars` seeds `random.Random` from SHA-256 of seed/instrument to generate a labeled synthetic test price path. No secret generation or authentication uses this PRNG. Retained for reproducibility; test checks same-seed behavior and fixed representative values. Predictability makes it unsuitable for cryptography or market evidence. Remaining B311 line 125. |
| B311 `stat_validation.py:116` | `block_bootstrap_mean` uses seeded block selection for a circular statistical bootstrap, not credentials or nonces. Retained; deterministic interval test added. Statistical stationarity/block-size/selection limitations remain. Remaining B311 line 116. |
| B105 `verification.py:59` | The literal `pass` key was a boolean status, not a password, **but inspection found a separate real gating defect**: it was always `True` even when `research_eligible` was false. Now it fails closed for unrecognized, mismatched or mixed instrument/source bars and mismatched quote source, records `NO_ELIGIBLE_DATA_SOURCE`, and preserves NO_TRADE. Tests cover known, unknown, mixed and mismatched source cases. The old literal warning disappears because the actual gate now uses the result, not because the scanner was suppressed. Source labels still do not prove provider origin. |
| B105 `verification.py:78` | `pass: True` represents fundamental/macro context assessed, not a credential; thin evidence is separately evaluated by adversarial checks. Remaining B105 at line 88. |
| B105 `verification.py:108` | `pass: True` is explicitly recorded as neutral/not assessed when no portfolio context exists, not a credential. Remaining B105 at line 118. It is not evidence of actual portfolio assessment. |
| B105 `verification.py:116` | `pass: None` is a pending risk gate, not a credential; execution risk is evaluated separately. Remaining B105 at line 126. |

The new eligibility gate uses the instrument registry as a conservative mapping
only. `KRAKEN_PUBLIC` is not currently listed for BTCUSDT/ETHUSDT in that
registry, so Kraken source research is rejected until its mapping is reviewed
and deliberately reconciled. Do not treat source labels, registry declarations,
or `REAL_SOURCE_AVAILABLE` as independent provider verification. No source was
added to the registry merely to make the test pass. Kraken's XBTUSDT is
BTC/USDT, not BTC/USD, and no USD/USDT equivalence is asserted.

## Dashboard and fail-closed corrections

All current dynamic dashboard output uses `textContent`/safe option text;
market, provider, archive, prediction, user input and error strings are not HTML,
URLs, CSS or executable handlers. Requests use a same-origin allowlist and
bounded instrument/source syntax. CSP is an additional defense, not proof of
security. Credential-like keys, the entered token and generic errors are
redacted where recognized; no generic filter can identify every unknown secret
embedded in an arbitrary text value. Do not put secrets in market/archive data.
The token is not put into localStorage, sessionStorage, URL or cookies. UI role
selection is not authorization; HTTP tests verify the server rejects reader
POSTs and operator-only actions. Existing tests inspect server stdout/stderr and
access audits for token/query leakage.

A new session-generation guard discards responses arriving after lock or token
change; lock clears the token variable, input and rendered protected views. A
request already sent may still be processed by the server, and its browser
network buffers can retain request data until completion; locking is not a
transaction cancellation or secure memory erasure. Clear old PWA service workers
and site data on clients that may have cached the former shell, particularly
offline. GET endpoints `/api/lab` and `/api/discovery` no longer run experiments;
use their operator POST equivalents. Request auditing is intentionally a write.
The application remains loopback-only and not designed for public exposure.

A separate engine failure path had caught all provider errors and regenerated
replay bars regardless of the disabled-fallback setting. It now records only
exception class, returns `INSUFFICIENT_EVIDENCE` / `DATA_UNAVAILABLE`, and does
not create an observation, prediction or order. When the existing failover
feed is explicitly configured to allow replay, its result remains synthetic,
and the cycle adds `PROVIDERS_UNAVAILABLE_SYNTHETIC_REPLAY_ONLY` so the fallback
is visible. Tests cover both paths; replay is not genuine acquisition.

## Actual acquisition attempt and reopened archive

Fresh sandbox archive `/tmp/dy-final-acceptance-attempt.db`: Binance BTCUSDT
1h range with sandbox-clock endpoints `2026-12-06T01:00:00+00:00` through
`03:00:00+00:00` failed `URLError`, cursor unchanged. Kraken BTCUSDT/XBTUSDT
1h, count 2 failed `URLError`. Direct probes for each bounded HTTPS endpoint
reported `SSLZeroReturnError` errno 6, TLS EOF; **no HTTP status or response**
was received. This is an environment connectivity failure, not evidence of a
provider outage, origin identity or successful acquisition. The database was
closed and reopened: SQLite integrity `ok`, two recorded failed attempts, zero
bars, zero Binance/Kraken receipts and zero links. Those failed attempts do not
represent connectivity verification.

Genuine accepted observations: **0**; genuine instruments: **0**; verified
coverage: **0**; verified-real resolutions: **0**. No supervised unrestricted
host was provided. `26_phase4b_external_acceptance_runbook.md` describes the
actual HTTPS, TLS/identity review, receipt, cursor/restart, raw-to-observation,
reopen, later resolution and independent recovery workflow; its preparation is
not evidence that the workflow succeeded.

## Tests and reproducibility

- `NODE_PATH=/tmp/dy-dashboard-js/node_modules python3 -m unittest discover -s tests -v`:
  **207 passed, 0 failed, 0 skipped** (jsdom installed test-only outside repo).
- Dashboard security: 4 passed, including jsdom script, event-handler,
  malicious URL, auth selector, redaction and delayed-response lock tests.
  Local startup/auth subprocess: 4 passed. This does not include a real browser.
- New final security checks: 5 passed (eligibility provenance, failed/empty
  providers, explicit labeled fallback and seeded replay/bootstrap results).
- Binance fixture tests 8, Kraken fixture tests 3, HTTP transport fixture tests
  5, evidence/lifecycle checks 2 passed. None is provider acceptance.
- Local snapshot/restore and WAL backup tests 4 passed; fixture lifecycle
  recovery tests 3 passed. No off-host exercise occurred.
- `python3 -m compileall -q nexus_ai scripts tests`, `node --check` on dashboard
  and test JavaScript, `python3 -m pip check`, `git diff --check`: passed.
  The fresh failed-attempt archive's `scripts/verify_archive.py` returned
  `integrity_check: ["ok"]`, no errors and zero receipts/links.
- Bandit: 5 LOW, **exit 1**, described above. Do not call this a clean scan.

## Remaining prerequisites

Obtain an independent security reviewer and a real browser test environment;
reconcile the source registry with independently verified provider mapping;
obtain a user-controlled unrestricted host with an independently verified clock,
provider origin and genuine persistent bars; execute the external acceptance
runbook including real elapsed research/resolution; and conduct a separate-host
controlled backup, encrypted transfer, isolated restore and interruption drill.
None can be inferred from fixtures or local copies. Review current rights,
network controls, credentials and deployment controls before exposing anything.

GitHub verification on this repository: `gh pr view 1 --repo
jamesrudh-arch/DY-TRADES` returned “Could not resolve to a PullRequest with the
number of 1”; `gh pr list --state all` returned `[]`. No PR was created,
closed, merged or otherwise modified, and no PR #1 relationship can be
verified from that response. Branch history was preserved.
