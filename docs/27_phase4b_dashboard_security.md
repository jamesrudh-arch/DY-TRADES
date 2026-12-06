# Dashboard security and external acceptance preparation

> Historical milestone report: current re-audit and scanner results are in
> `28_phase4b_final_acceptance.md`. Lab/discovery GETs no longer run for any
> role; in-flight responses are discarded when a dashboard session is locked
> or changed. These subsequent changes supersede conflicting wording below.

2026-12-05. Starting commit `5883bc02b0acee6d4bdf1c960ddbb0371238deeb`,
branch `arena/74bfeb06-dy-trades`. This document supersedes older statements
that the development dashboard lacks token entry or still uses `innerHTML`.
Phase 4B remains incomplete; this is not a hosted or production deployment.
The external procedure is in `26_phase4b_external_acceptance_runbook.md`.

## Dashboard data-flow audit

Before this change, `static/index.html` interpolated API values into 16
`innerHTML` assignments: state and risk badges, accounts, instruments,
decisions, market eligibility, predictions, portfolio, provider health and
errors, lab, observations, research, model statistics and discovery. Market
metadata, provider-derived strings/errors, imported or stored observations,
user-supplied context and prediction payloads could reach these renderings.
Archive report and acquisition status already used `textContent`, but their
records, descriptions and receipts must still be treated as untrusted. No
retrieved external page is needed for the dashboard; strings or URLs in any
API data are untrusted, including data labeled as a provider response. The
old hidden live broker credential form was removed rather than re-enabled.

All dashboard behavior is now in `static/dashboard.js`; untrusted values are
rendered via `textContent` or `option.textContent`, never parsed as HTML.
JSON output replaces the old HTML tables; functionality remains available but
presentation changes. Instrument options are restricted to bounded canonical-ID
characters before being used as values; request URLs are fixed same-origin
allowlisted paths and fixed/encoded parameters. Data-provided URLs are never
links, script sources, CSS, or navigation targets; redirects are rejected.
The static response has `script-src 'self'`, `default-src 'none'`,
`connect-src 'self'`, `base-uri 'none'`, `form-action 'none'`, frame denial,
`nosniff` and `no-store`; inline styles are still allowed for the static CSS.
The former offline service worker is retired and deletes its old shell cache on
activation. Existing clients that previously installed the PWA should remove
old site data/service workers before using the new dashboard, especially while
offline; an already installed stale service worker cannot be remotely erased
while that client remains offline.

Errors shown to the user are generic. Known credential-like JSON fields, error
fields, the entered token in keys/values and common query-style secret patterns
are redacted before display. These are defense in depth, not a guarantee that an
arbitrary unknown secret disguised as ordinary data can be recognized. Do not
import credentials into an archive, logs, provider responses or prediction
content. The server omits detailed broker state from unauthenticated health.
Browser extensions, compromised local accounts, physical access, browser memory
and an attacker controlling the served script remain outside this protection.

## Access architecture and tests

Development binds only loopback. Its HTML/script shell is accessible without a
token, but no protected request is made before the user enters a token. The
password input is cleared immediately; token remains in a closure in page
memory and is not written to local/session storage, cookies, URL or logs. Lock
clears token, protected views and selection. The reader/operator selector only
controls button availability; it never confers authority. The server checks
private distinct reader/operator token files on each protected request; a reader
cannot POST or call the lab/discovery GET endpoints that persist experiments.
The dashboard uses POST for those actions. Portfolio GET calculations no longer
persist snapshots; archive GET opens the DB read-only without initializing
prediction schemas (a missing schema is reported unavailable rather than
created by a reader). Request audit events are still written by the server.
Staging's allowlist does **not** serve the dashboard; its API remains separate.
Live connect, authorization and orders are denied and promotion remains locked.
The server does not support remote/public binding; no gateway has been deployed.
Loopback is not a substitute for local host trust, TLS, individual identity,
MFA, browser hardening or a reviewed private gateway. Shared tokens are not
individual identities.

`tests/dashboard_security.js` executes the actual dashboard code in jsdom with
malicious `<script>`, `<img onerror>`, event-handler and `javascript:` URL
payloads in market/provider metadata, observations, predictions, error-like
fields and archive status. It checks payloads remain text, no injected elements
or handlers appear, unsafe instrument selection makes no request, entered token
and credential fields are not displayed, role buttons are locked, server 403 is
not expanded into an error detail, and fabricated `VERIFIED` status does not
change the displayed verified stages. The test also exercises legitimate
selection, reads, lock and POST denial. `tests/test_dashboard_security.py`
checks forbidden sinks, CSP, server authentication, reader restrictions,
read-only archive access and unchanged portfolio snapshot count. This is a
jsdom/HTTP test, **not** a real-browser penetration test; CSP behavior, browser
extensions and actual remote threat scenarios have not been independently
assessed. Node and jsdom are optional test-only dependencies, not runtime
requirements. To reproduce including the DOM test:

```sh
mkdir -p /tmp/dy-dashboard-js
npm install --prefix /tmp/dy-dashboard-js jsdom@26.1.0 --no-audit --no-fund
NODE_PATH=/tmp/dy-dashboard-js/node_modules python3 -m unittest discover -s tests -p 'test_dashboard_security.py' -v
```

Without node/jsdom, the DOM test explicitly skips; the Python static/HTTP tests
still run. The local server is not a public administrative interface and has no
remote-access profile. Never treat CSP or client-side button disabling as the
server authorization boundary.

## Bandit residuals, individually reviewed

Bandit 1.9.4 scans `nexus_ai scripts`. At baseline and after this milestone it
reports 6 LOW findings and returns exit **1**, because any reported issue causes
nonzero default exit; this is not a clean/passing scan. There are no broad
suppressions or weakened scanner settings.

| Finding | Exact path | Investigation and disposition |
|---|---|---|
| B311 | `nexus_ai/market_data.py:125` | Seeded `random.Random` generates explicitly synthetic replay prices; it is never used for authentication, tokens or cryptography. Deterministic replay tests cover its use. Predictable by design; not real-price evidence. |
| B311 | `nexus_ai/stat_validation.py:116` | Seeded `random.Random` selects blocks for a reproducible circular bootstrap, not secrets. Stationarity, block-size, selection and coverage limitations remain. |
| B105 | `nexus_ai/verification.py:59` | Dictionary key `pass` holds boolean eligibility status, not a hardcoded password. Retain API. |
| B105 | `nexus_ai/verification.py:78` | Dictionary key `pass` holds boolean assessment status, not a password. Retain API. |
| B105 | `nexus_ai/verification.py:108` | Dictionary key `pass` holds neutral portfolio-fit status when no context is supplied, not a password; this is recorded as not assessed. Retain API. |
| B105 | `nexus_ai/verification.py:116` | Dictionary key `pass` holds `None` (unknown) for a gate, not a password. Retain API. |

Do not use the seeded PRNGs for secrets. The scanner findings remain visible
because suppressing or renaming API keys to eliminate noise would not establish
security. Phase 4B security is not independently certified.

## Operational evidence and limits

The dashboard separates recorded attempts, provider connectivity, genuine
response, raw receipts, accepted observations, persistence, reopening, verified
coverage and resolver consumption. Fixture/failed data can only produce
unverified counts; it cannot set a verified status. The new read-only
`scripts/archive_evidence.py` exports machine-readable metadata, cursor,
receipt/link counts, database integrity and explicit unverified stages. Exit 0
means only locally consistent nonempty linked data, **not** provider acceptance.
Test fixture counts are never promoted to genuine data. Independent provider
origin and verified-real scoring do not exist in the current architecture.

A repeat sandbox Binance and Kraken BTCUSDT 1h attempt each failed with
`URLError` caused by `SSLZeroReturnError` errno 6 TLS EOF before HTTP. The
Binance cursor did not move; a fresh DB reopened with integrity `ok`, one
recorded failed attempt for each provider, zero receipts, zero links and zero
bars. No conclusion about provider outage follows. No unrestricted external
host or independently controlled recovery destination was supplied. Existing
local snapshot/transfer/restore and SIGKILL tests use mock data and are not
independent off-host recovery. The runbook states which parts need genuine
elapsed market data, independent supervision and host separation. **Genuine
accepted observations: 0; verified historical coverage: 0; verified-real
resolutions: 0; off-host recovery: UNVERIFIED.**

## Verification results for this milestone

- Full suite with test-only jsdom available: **202 passed, 0 failed, 0 skipped**
  (`NODE_PATH=/tmp/dy-dashboard-js/node_modules python3 -m unittest discover -s tests -v`).
- Dashboard security: 4 passed (including the jsdom injection test); local
  subprocess auth/start/restart: 4 passed.
- Binance backfill fixtures: 8 passed; Kraken fixtures: 3 passed; bounded HTTP
  transport fixtures: 5 passed; evidence-export/lifecycle checks: 2 passed.
- Local backup/recovery: 4 passed, including WAL backup and two interruption
  modes. These are not off-host tests.
- Compilation (`python3 -m compileall -q nexus_ai scripts tests`), JavaScript
  syntax (`node --check static/dashboard.js`), `pip check` and diff check passed.
- Reopened failed-attempt database: SQLite integrity `ok`, 0 receipts, 0 links;
  JSON evidence command returned **1** for empty observations and
  `NOT_ACCEPTED`, as intended. Bandit returned **1** with the six low findings
  listed above, not a pass.
