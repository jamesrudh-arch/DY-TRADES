# Phase 4B closure order: verified results and decision

**Decision: NOT COMPLETE.** This report supersedes current-status statements in
older closure reports; their evidence and historical claims are preserved. No
verified genuine market observations, trusted UTC, independent security review,
or independent off-host recovery have been established. No model promotion,
live authorization or live execution was enabled. The repository was clean on
`arena/74bfeb06-dy-trades` at `a0999bebdce0240d5ca6128bf39b56030f8c3782`,
with fetched origin at the same commit, and PR #1 open against main with no
reviews or checks reported at the start of this work.

## Measurable closure criteria

| Gate | Outcome and executable completion condition | Evidence |
|---|---|---|
| Security findings | **PARTIAL.** All seven starting findings were examined; one exposed a genuine assessment gate weakness and was corrected. Six LOW findings remain unsuppressed and require independent adjudication or genuine remediation; the complete Bandit scan must then meet the required finding-free gate. | Finding table below; `evidence/phase4b-final-closure-order/bandit.json` |
| Independent security review | **BLOCKED.** A reviewer independent of this implementation session must examine code, findings, runtime controls and produce an attributable assessment, with no unresolved high/critical issues. | PR has no review; authenticated GitHub identity is PR author and sole listed collaborator. Code scanning endpoint returns 403. Separate local Semgrep scan is supplementary automation, not independent human review. |
| Genuine acquisition and provenance | **BLOCKED.** On a permitted, independently reviewed host acquire at least 140 contiguous recent closed hourly BTCUSDT bars from an authorized source, preserve HTTPS receipt/observation links, verify identity, timestamps, rights and lineage; exercise restart and later resolution after actual elapsed time without fabricating a forecast. This is the existing runbook scenario, not a claim that a zero-trade outcome fails by itself. | `26_phase4b_external_acceptance_runbook.md`; prior attempts `evidence/phase4b-closure/`; fresh environment diagnostics below. No genuine new observations were obtained here. |
| Trusted time | **BLOCKED.** Independently establish authenticated synchronization, independently examine source identity, current synchronization, offset, uncertainty, freshness and disagreement, and validate fail-closed runtime policy. Resolve the session date versus sandbox clock discrepancy. Preserve observations without changing historical timestamps. | `evidence/phase4b-final-closure-order/environment.txt`; clock fixtures in `tests/test_clock_safety.py`; guard is detection only, not UTC authentication. |
| Independent off-host recovery | **BLOCKED.** Transfer a consistent, verified snapshot to a separately controlled encrypted destination and restore on a separate isolated host; independently compare source/restored hashes and counts, verify SQLite and receipt/ledger lineage, interruption handling and relevant state including stop/idempotency. Record source/destination separation and reviewer evidence. | Local snapshot, transfer, SIGKILL and journal restart tests pass; `tests/test_phase4bi4r_recovery.py` and `tests/test_paper_journal.py` are same-host fixtures, not off-host evidence. |
| Risk and kill switch | **PARTIAL.** Local durable-paper risk, stop persistence, pending-fill stop, duplicate and malformed-input tests pass. Final controls need independent review; mid-price risk estimates omit modeled final fees/slippage and marks lack independently verified provenance. | `tests/test_paper_journal.py`, `tests/test_risk_input_safety.py`, `tests/test_portfolio_mark_safety.py`. |
| Regression, browser and restart | **LOCAL PASS.** Run full suite with a real sandboxed browser and restart tests. This is not independent hosted acceptance or a penetration test. | 241 passed, zero skipped; `evidence/phase4b-final-closure-order/unittest.log`. Browser 143.0.7499.0, sandbox and web security enabled, three expected denials, no unexpected console or page errors. |
| Evidence and high/critical closure | **NOT VERIFIED.** Preserve source and independent reviewer evidence and resolve any critical/high issues in that review. Automated tools alone cannot establish that no such issue exists. | Bandit had six LOW and zero scanner errors; selected local Semgrep rules reported zero matches, not a comprehensive security assessment. |

## Starting Bandit findings investigated

This is the implementation session's technical analysis, **not independent
adjudication**. Nothing was suppressed, and deterministic statistical test
inputs were not replaced with cryptographic randomness to disguise warnings.

| Initial finding at `a0999be` | Concern, inspection and outcome |
|---|---|
| B311 `nexus_ai/market_data.py:145` | Mersenne Twister is predictable and must never generate secrets. `ReplayFeed.bars` uses it for a deliberately labelled synthetic, reproducible price path; input seeds are not credentials. Existing deterministic baseline tests pin behavior. Not an authentic market source; warning remains. |
| B311 `nexus_ai/stat_validation.py:116` | Seeded pseudorandom indices select blocks in a statistical bootstrap, not credentials or nonces. Existing reproducibility tests pin output; stationarity and block-size limitations remain. Warning remains. |
| B105 `nexus_ai/portfolio.py:358` | Boolean verdict field named `pass`, not a password. This is the early invalid-input fail-closed return. Mark safety tests cover missing, nonfinite, nonpositive and malformed inputs; warning remains. |
| B105 `nexus_ai/portfolio.py:366` | Boolean verdict field, not a password. This separate return rejects aggregate exposure overflow. Regression covers nonfinite notional; warning remains. |
| B105 `nexus_ai/verification.py:88` | Boolean verdict field, not a password, **but was unconditionally true even if both assessment reports were absent**. Gate now requires one fundamental and one macro assessment with recognized statuses; absent, duplicate or erroneous reports fail closed. Explicit insufficient evidence remains visible and is separately handled by adversarial review. Regression tests exercise these cases. This specific hard-coded verdict warning no longer occurs because behavior changed. |
| B105 `nexus_ai/verification.py:118` | Boolean `False`, not a password. Missing **or malformed** portfolio context now fails closed; regression covers non-dictionaries and nonboolean verdicts. Warning remains at line 124. |
| B105 `nexus_ai/verification.py:127` | `None` marks risk approval as pending, not a password. The report's former `ALL_VERIFICATION_GATES_PASSED` reason incorrectly implied risk had already passed; it now explicitly says `RESEARCH_GATES_PASSED_RISK_PENDING`. Durable paper submission separately evaluates risk. Warning remains at line 133. |

Final Bandit 1.9.4, `python3 -m bandit -r nexus_ai scripts -f json`, exit 1:
six LOW (two B311 and four B105), zero scanner errors. The separate Semgrep
1.141.0 OSS scan used local rules from `semgrep/semgrep-rules` commit
`8eb1ac1eaf0926a8b0434a68552f74edcda40db4`: 96 Python and 10 browser-JS
rules, 51 tracked files, zero matches/errors. Its JSON and log are preserved.
It is not a substitute for independent review and does not demonstrate that
other classes of vulnerability are absent. No code or project information was
submitted to an external scanning service.

## Provider alternatives and environment

Outbound access in this execution environment is restricted to GitHub, npm
and PyPI hosts. Direct provider and NTS hosts are not on that allowlist; no
proxy or host restriction bypass was attempted. Previous Binance and Kraken
requests, before this constraint was clarified, ended in TLS EOF before any
HTTP response; that does not prove an upstream outage, rate limit, bad CA or
regional restriction. On this run DNS resolution succeeded for Binance,
Kraken, Coinbase Exchange and Binance Vision, but resolution is not HTTPS
connectivity. Default TLS has hostname checking and CERT_REQUIRED, with 143
CA certificates; no proxy environment variables were present. See
`evidence/phase4b-final-closure-order/environment.txt`. No provider-specific
credential environment variable names were found; no credential values were
read or stored. Public Kraken OHLC requires no API authentication; Coinbase
Exchange candle docs describe public bucket data and a 300-candle request cap.
Neither endpoint can be contacted here within the explicit egress policy, so
HTTP status, schemas, rate limits in this runtime, freshness and provider
identity remain **unobserved**. Do not classify search snippets, package data,
replay, a GitHub mirror, or provider documentation examples as fresh genuine
observations. Prior instruction requires an initial source to pass full
acceptance before expansion; no speculative unverified adapter was added.

Source references: [Kraken historical-data documentation](https://docs.kraken.com/exchange/guides/general/historical-data),
[Coinbase Exchange candle documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles),
[Binance public-data documentation](https://github.com/binance/binance-public-data).
Binance's official archive is served from `data.binance.vision`, which is not
an allowed sandbox host; its documentation and sample rows are not receipts.
Access rights and data-retention terms require independent confirmation for the
actual deployment and intended use.

## Time and recovery investigation

Chrony's local diagnostics show stratum 0, `Not synchronised`, one unusable
local PHC source and no authentication-data rows. The wall/monotonic guard now
also checks between acquisition cycles, cumulative drift since the process
anchor, and the clock sample before resolution and monitor research; detected
steps or excessive drift latch the worker off and prevent later actions. Tests
cover both jump directions, accumulated drift and a step after acquisition.
An already committed batch is retained if the subsequent pre-resolution check
fails; the cycle reports failure and does not resolve predictions. The guard
is process-local, cannot detect a constant incorrect clock, a jump that reverses
between samples, or changes while stopped, and does not provide trusted UTC.
Other server/archive paths do not have an authenticated time gate.

[RFC 8915](https://www.rfc-editor.org/info/rfc8915/) specifies NTS key
establishment using authenticated TLS and authenticated NTP packets; it does
not prove that an authenticated server is correct or independent, or prevent
all packet-delay attacks. A defensible external architecture would use a
reviewed NTS-capable client and multiple independently operated sources,
check actual authentication/synchronization, offset, uncertainty, age and
source disagreement, and fail closed if evidence expires or disagrees. The
required NTS-KE and NTP destinations are outside this sandbox's outbound
allowlist, and no independently verifiable NTS result has been obtained.
HTTPS Date headers are not NTS, and their agreement is not trusted time.

A genuinely independent recovery environment is not present in the available
workspace. GitHub Actions has no existing workflows; runner and permissions
APIs return 403, so hosted runner availability cannot be inferred. GitHub code
scanning also returns 403. Creating a local copy, a finite subprocess, or a
GitHub commit is not a separate controlled destination plus isolated recovery
host. Existing fixture snapshot/export and interruption tests do not meet the
independent acceptance gate. The separate archive and paper journals are not a
single atomic cross-database recovery point.

## Verification command

```sh
LD_LIBRARY_PATH=/tmp/dy-nss-src/dist/Linux6.1_x86_64_cc_glibc_PTH_64_OPT.OBJ/lib \
NODE_PATH=/tmp/dy-real-browser/node_modules:/tmp/dy-dashboard-js/node_modules \
DY_TEST_CHROMIUM=/tmp/chromium python3 -m unittest discover -s tests -v
```

Exit 0; 241 tests passed. `compileall`, `node --check` for both JavaScript
files, `pip check` and `git diff --check` passed locally. Temporary browser,
Semgrep and Bandit dependencies are not project runtime dependencies or
persistent artifacts.
