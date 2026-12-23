# Phase 4B closure and independent-verification execution

**Acceptance: BLOCKED.** Phase 4B remains incomplete; Phase 5 has not begun.
This report supersedes current-status statements, not the historical record, in
`28_phase4b_final_acceptance.md`. No genuine verified observation, verified
coverage, verified-real resolution, external recovery, independent review or
public deployment has been obtained. No live authorization, broker execution
or model promotion was enabled.

## Scope and status

| Requirement | Status | Evidence and limitation |
|---|---|---|
| Prior report and committed finding history examined | PASS | Read all of `28_phase4b_final_acceptance.md` and inspected relevant code and tests; the previous report remains unchanged. |
| Five remaining Bandit findings investigated | PASS | Source and consumers inspected; one associated real portfolio-gate weakness fixed. Complete post-change scan preserved below. |
| Independent adjudication of possible scanner false positives | BLOCKED | These are this implementation session's analyses, not an independent review; all five findings remain unsuppressed. |
| Scanner has no findings | FAIL | Bandit reports five LOW findings and exits 1. No blanket exclusions or suppressions. |
| Dashboard real-browser checks | PASS | Actual Chromium against a local process, with sandbox and web security enabled; specific scope and limitations below. |
| Independent security assessment / penetration test | NOT VERIFIED | Local automated tests, even with a real browser, are not an independent assessment. |
| Genuine provider acquisition and origin verification | BLOCKED | Restricted egress; last real requests ended during TLS before HTTP. No unrestricted authorized host supplied. |
| Independent off-host recovery | BLOCKED | No independently controlled, authorized destination or isolated recovery environment supplied; local fixture copies do not count. |
| Clock accuracy and historical timestamp trust | NOT VERIFIED | GitHub HTTPS Date provides coarse corroboration of sandbox time, not an independent clock audit. Session date disagrees; cause unresolved. |
| UTC and receipt-order handling | PASS | Deterministic timezone, naive-time, receipt cutoff, prediction cutoff and future-receipt tests; not proof of trustworthy wall time. |
| Verified real-data research and resolution | BLOCKED | Zero verified genuine observations; no independent origin, coverage or elapsed real-data lifecycle. |
| Public hosting / live trading | NOT APPLICABLE | No public deployment requested or attempted; application remains paper-only. |

## Source and GitHub identity

At the start, branch `arena/74bfeb06-dy-trades` and fetched `origin` both pointed
to `20f0695082cb0149a8bd87334be7a19d1e0d0582`, 0 ahead/0 behind, with a clean
worktree. `origin` is `https://github.com/jamesrudh-arch/DY-TRADES.git`; GitHub
reported public repository `jamesrudh-arch/DY-TRADES`, default branch `main`.
`git ls-remote` showed main at `8b3d0e1c0a22a94a81dd09d30a49a677e91d68ab`
and this working branch at the above commit. `gh pr view 1` returned GraphQL
“Could not resolve to a PullRequest with the number of 1”; `gh pr list --state
all` returned `[]`. Thus a PR #1 relationship is **NOT VERIFIED**, not proven
never to have existed. No PR was created, modified, closed or merged. Work and
push are restricted to the current branch; this report does not predict its
own resulting commit hash.

## Bandit findings and correction

Post-change command, Bandit 1.9.4:

```sh
PYTHONPATH=/tmp/dy-security-tools python3 -m bandit -r nexus_ai scripts -f json -o docs/evidence/phase4b-closure/bandit.json -q
```

Exit **1**; five LOW issues, two HIGH confidence, three MEDIUM confidence;
zero scanner errors, zero skipped tests and zero `nosec` lines. The complete
machine-readable output, including code excerpts and metrics, is
[`evidence/phase4b-closure/bandit.json`](evidence/phase4b-closure/bandit.json).
The following reasoning is not independent-review evidence.

| Finding | Investigation, decision and security implications |
|---|---|
| B311 `market_data.py:125` | `ReplayFeed.bars` uses SHA-256-derived deterministic seed with `random.Random` solely for explicitly synthetic paths. It is predictable and unsuitable for secrets or genuine market evidence; no credential generation was found on this path. Kept for reproducible fixtures, unsuppressed. Existing `test_deterministic_replay_and_bootstrap_baseline` pins representative output. |
| B311 `stat_validation.py:116` | Seeded `random.Random` selects circular blocks for statistical bootstrap, not authentication or nonce generation. Predictability and stationarity/block-size/selection limitations remain. Kept reproducible and unsuppressed; existing regression checks the interval. |
| B105 `verification.py:88` | Boolean `pass` is a gate key, not a password. Fundamental/macro discipline reports run even when context is thin; insufficient evidence is visible in reports and considered by adversarial checks, rather than this boolean proving fundamentals are sufficient. This finding remains unsuppressed and needs independent review of business semantics. |
| B105 `verification.py:118` | The boolean key is not a credential, but source review found the prior missing-portfolio branch gave a neutral `pass: True`. That could allow qualification without portfolio context if other gates passed. Changed to `pass: False` plus `PORTFOLIO_FIT_UNASSESSED`; only literal boolean `True` in a supplied check passes, so truthy strings and integers cannot bypass it. `test_unassessed_or_nonboolean_portfolio_never_qualifies` exercises missing, malformed and explicitly passing checks. The engine supplies its portfolio check; archive research supplies none, so its verification cannot qualify for paper without assessment. Remaining warning is on `pass: False`, not a secret. |
| B105 `verification.py:127` | `pass: None` denotes a pending, not-yet-evaluated risk gate, not a password or positive risk verdict. Engine paper-order path separately calls `risk.evaluate` and returns without placing an order if not approved. This does not establish that every conceivable consumer enforces risk; independent review remains needed. |

The previous eligibility gate correction remains in place: unknown, mixed or
mismatched source/instrument labels fail closed. Registry labels still do not
prove provider identity. Kraken is not added to the registry merely to pass a
check; XBTUSDT is BTC/USDT, not evidence of BTC/USD equivalence. No replay
result is treated as real or as evidence of trading skill.

## Actual browser execution

Installed test-only `@sparticuz/chromium@143.0.4`, `playwright-core@1.57.0`
and `jsdom@26.1.0` outside the repository. Because system NSS/NSPR libraries
were absent, temporary source builds used Mozilla NSS `NSS_3_115_RTM` commit
`0803de75d2d89e1e583beb9a3f03f322dc65fd45` and NSPR `NSPR_4_36_RTM` commit
`37a602809431a28b2a252baf43730d6321b1249e`. The full NSS build did **not**
complete: after the needed shared libraries were produced, building `selfserv`
failed for missing `zlib.h`. Those libraries nonetheless allowed the test-only
Chromium executable to run; this is not a validated independent NSS deployment.
The browser reported `143.0.7499.0`. Chromium was launched headless with
`chromiumSandbox: true`; CDP command-line inspection confirmed absence of
`--no-sandbox`, `--disable-web-security` and `--ignore-certificate-errors`.

`tests/test_dashboard_browser.py` starts a real loopback development server
with temporary per-role credentials and a deliberately hostile **fixture** in
its prediction store. `tests/dashboard_browser.js` checks an unauthenticated
401; reader access; client-side operator selection with server-side 403;
authorized operator paper kill-switch action; text-only handling of script,
event-handler, SVG and `javascript:` payloads; no token in URLs, rendered
output, local/session storage, cookies, server logs or inspected audit entries;
lock and reload; and a real delayed response after lock and after changing
token. Zero orders were recorded. Result: one browser integration test passed,
zero page errors, zero unexpected console errors, two expected 401/403 console
errors. Injection data are fixtures, not provider observations. The test does
not prove the absence of every leak, cancel already-sent server requests, test
all browser families or constitute penetration testing. A developer without
these optional external test dependencies will see a skip; the run below did
execute it. Earlier jsdom tests remain jsdom tests, not browser evidence.

## Provider and clock investigation

The previous genuine attempts used the sandbox clock, not retroactively edited:
Binance BTCUSDT range `2026-12-06T01:00:00+00:00` to `03:00:00+00:00`,
attempt recorded `2026-12-06T03:51:38.651638+00:00`; Kraken BTCUSDT/XBTUSDT
count 2 recorded `2026-12-06T03:51:38.683066+00:00`. Both recorded `FAILED`,
`URLError`, with direct probes showing `SSLZeroReturnError` errno 6 (TLS EOF)
before any HTTP response; Binance cursor did not advance. Fresh, reopened local
SQLite integrity was `ok`, with two failed attempts, zero bars and zero raw
receipts. Local machine-readable exports are in
`evidence/phase4b-closure/archive-attempts.json`, `binance-local-evidence.json`
and `kraken-local-evidence.json`; each archive evidence command exited 1 because
there are no linked observations. Their local hashes and counts do not attest
provider origin or tamper resistance. The underlying temporary database is not
a retained independent artifact.

For diagnosis, both provider names resolved to IPv4 addresses; DNS resolution
alone does not establish a usable connection. Python OpenSSL 3.0.20's default
context had `CERT_REQUIRED` and hostname checking enabled. A direct,
certificate-validated HTTPS request to `api.github.com` returned HTTP 200, so
TLS and trust are usable for that approved host. That does not prove provider
certificates, provider-side rejection, or the exact cause of the EOF. Egress is
explicitly restricted to approved hosts, which do not include Binance or Kraken;
we did not circumvent it, disable certificate validation, or manufacture
responses. No newly authorized unrestricted host was available for a repeat.
Genuinely verified observations, verified instruments, verified coverage and
verified-real resolutions remain **zero**.

The user-local session metadata reports 2026-12-05 UTC, while sandbox UTC
reported 2026-12-06. A certificate-validated GitHub response carried
`Date: Sun, 06 Dec 2026 09:36:39 GMT`, bracketed by the sandbox's
`2026-12-06T09:36:39Z` before/after sample; response caching was allowed for 60
seconds. This is coarse third-party corroboration, not a certified clock or an
explanation for the discrepancy. We did not rewrite any prior timestamps.
`test_timezone_normalization_and_receipt_ordering` verifies conversion of +02:00
to UTC, rejection of naive timestamps and bars not yet closed, and the exact
receipt cutoff; existing archive-cycle tests also exercise future-receipt and
prediction cutoffs. These are local deterministic checks, not a trusted-time
attestation. Independent clock review is still required before using time as
external evidence.

## Recovery and further prerequisites

Local backup/restore and WAL/interruption tests use fixtures and local storage;
they do not demonstrate independent recovery. Before acceptance an authorized
owner must supply a separately administered destination and isolated restore
host, specify access/transfer/encryption/retention controls, and supervise a
real snapshot, off-host transfer, interrupted-transfer handling and independent
restore/integrity/link verification. The runbook in
`26_phase4b_external_acceptance_runbook.md` describes preparation, not a
completed drill. An independent reviewer must also inspect the scan findings,
security design, provider identity, timestamp trust and resulting evidence. A
user-controlled unrestricted host must demonstrate genuine provider responses,
rights, provenance, persisted closed bars, restart, consistency, coverage and
later real-data research/resolution before an initial provider can be accepted.
No local copies, source labels, simulations or success exit codes substitute.

## Tests and preserved execution results

```sh
LD_LIBRARY_PATH=/tmp/dy-nss-src/dist/Linux6.1_x86_64_cc_glibc_PTH_64_OPT.OBJ/lib \
NODE_PATH=/tmp/dy-real-browser/node_modules:/tmp/dy-dashboard-js/node_modules \
DY_TEST_CHROMIUM=/tmp/chromium python3 -m unittest discover -s tests -v
```

Exit 0: **210 tests passed, 0 failed, 0 skipped**, including actual Chromium
and jsdom; complete test output is
[`evidence/phase4b-closure/unittest.log`](evidence/phase4b-closure/unittest.log).
`python3 -m compileall -q nexus_ai scripts tests`, `node --check
static/dashboard.js`, `node --check tests/dashboard_browser.js`, `python3 -m
pip check`, and `git diff --check` all exited 0. Dependencies and built browser
libraries were temporary; the commands reflect this environment, not a
self-contained production setup. Local tests do not overcome the independent
acceptance blockers above.
