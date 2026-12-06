# Phase 4B Increment 4 — remediation and acceptance gate

> Historical snapshot: superseded by `28_phase4b_final_acceptance.md`. A later
> audit fixed an eligibility gate that unconditionally passed, blocked mutating
> GET routes, addressed in-flight dashboard lock races and removed an engine
> path that could override disabled synthetic fallback. Refer to the later
> report for current findings and unresolved acceptance blockers.

2026-12-05. Branch `arena/74bfeb06-dy-trades`; starting commit
`6252e781985b405a9558897efc2b8252567357c7`. This report supersedes older
incompatible development/public-bind, live trading, dashboard and backup
instructions in earlier phase documents. Phase 4B remains **INCOMPLETE**; no
Phase 5 or public deployment was attempted. This is not a production or
independent security assessment.

## Baseline and individual Bandit findings

Reproduce with Bandit 1.9.4: `bandit -r nexus_ai scripts -f json` (exit 1
when findings exist). Baseline `python3 -m unittest discover -s tests`: 184
passing. Baseline Bandit: 12 findings, 1 high, 4 medium, 7 low. Remediation
scan: **6 findings, all low**, exit 1. No blanket exclusions or suppressions.
Baseline locations below are from the starting commit; the six remaining have
new line numbers shown in parentheses.

| Baseline | Assessment and disposition |
|---|---|
| HIGH B324 `market_data.py:124` | MD5 derived a seeded replay PRNG integer; not deserialization, an authentication digest, or evidence of code execution. Changed to SHA-256. Replay is still non-cryptographic. **Seed trajectories change**; regenerated bars cannot stand in for earlier stored trajectories or real outcomes. Determinism/label test added. |
| MEDIUM B608 `accountability.py:144` | SQL placeholders were constructed dynamically for a parameterized `IN` query, not injected values. Replaced with fixed, parameterized indexed lookups; existing conflict/resolution tests retained. |
| MEDIUM B310 `real_data.py:44` | Generic `urlopen` accepted arbitrary schemes, hosts, redirects and ambient proxies. Fixed allowlisted HTTPS hosts, disabled redirects and proxies, capped reads and sanitized provider failures. Tests reject file/HTTP/host spoofing/userinfo, redirects and overlarge responses. Host-level legacy allowlist is not a complete SSRF defense against compromised DNS or hosts, and network egress restrictions remain necessary. |
| MEDIUM B104 `server.py:388` | Default all-interface binding was a genuine exposure risk, amplified by optional development auth. Default and supported main bind now loopback only; Handler rejects non-loopback connections even if embedded elsewhere. |
| MEDIUM B608 `store.py:180` | Dynamic table identifiers came from fixed code constants, not user input. Replaced with fixed SQL, preserved count behavior. |
| LOW B311 `market_data.py:125` (125) | Seeded `random.Random` is intentional for reproducible synthetic replay, never a secret generator. Retained and explicitly synthetic. |
| LOW B112 `real_data.py:616` | Exception/continue hid quote failures; disabled-fallback flag was ignored. Failures now recorded by exception type and disabled fallback raises; regression verifies no silent replay. Labeled fallback remains possible only when explicitly allowed. |
| LOW B311 `stat_validation.py:116` (116) | Seeded PRNG is used for a statistical block bootstrap, not secrets. Retained for reproducibility, not cryptographic randomness. |
| LOW B105 `verification.py:59` (59) | Boolean dictionary key `pass`, not a password; retained API. |
| LOW B105 `verification.py:78` (78) | Boolean dictionary key `pass`, not a password; retained API. |
| LOW B105 `verification.py:108` (108) | Boolean dictionary key `pass`, not a password; retained API. |
| LOW B105 `verification.py:116` (116) | `pass: None` unknown gate status, not a password; retained API. |

Replay inspection: no pickle/marshal loading, shell invocation, eval or exec in
the replay feed. `CsvBarFeed` reads a caller-specified local path and is not an
HTTP file service; use only trusted local paths. These are inspected code paths,
not a claim that the full application is free of security defects.

## Server and local staging evidence

`python3 -m nexus_ai.server` binds `127.0.0.1` only; other bind configuration
is rejected. Development health/static assets are loopback-accessible; all
other GET endpoints require reader or operator and all POSTs require operator.
Staging validates distinct owner-only token files, a private ledger and a
separate existing private archive before opening the ledger; all allowed paths
require credentials, and the route allowlist is narrow. Missing/malformed token
configuration fails closed. CORS is not enabled, POST JSON is capped at 16 KiB
and checked against per-route schemas, and access audit omits tokens, bodies,
query strings and arbitrary paths. Live connection, authorization and order
routes are denied; promotion and live order execution remain disabled.

Automated subprocess tests actually started the staging server with temporary
private files, verified `127.0.0.1` connectivity and refusal on `127.0.0.2`,
401 for missing/invalid tokens, reader/operator distinction, operator access,
403 outside allowlist, malformed/oversized body rejection, secret-free logs,
and restart using the same DB. Actual starts reject a public bind, missing
secret and 0644 secret; existing tests reject equal tokens, symlinks and
production profile. An alternate direct Handler test rejects non-loopback
socket endpoints. Development subprocess tests also check missing credentials,
reader/operator restrictions and live-route denial. Reproduce with
`python3 -m unittest discover -s tests -p 'test_phase4bi4r_security.py' -v`
and `-p 'test_phase4bi4_staging.py' -v`. These are **local automated staging
checks**, not a deployed/hosted staging acceptance or penetration test.

The original dashboard makes raw fetches without token headers and therefore
cannot access protected routes. It also interpolates API data with `innerHTML`;
this is an XSS risk if rendered data is attacker-controlled. We intentionally did
not add browser token storage or a token entry form to that legacy UI. Use a
local authenticated API client; do not use this dashboard for untrusted data or
as a remote interface. Public deployment is unsupported: any future opt-in
requires a separate design for TLS, individual identity/MFA, secret rotation,
CSRF/XSS defenses, network isolation, rate limiting, monitoring and audit.
Static shared role tokens are not individual identity or MFA; loopback is not
protection against a compromised local account or malicious local software.

## Local snapshot, transfer and interrupted restore

`NEXUS_ENV=staging python3 scripts/staging_backup.py SOURCE SNAPSHOT` uses
SQLite online backup, local integrity/link verification, fsync and atomic
no-overwrite publication into an owner-only directory. `NEXUS_ENV=staging
python3 scripts/staging_recovery.py SNAPSHOT DESTINATION` checks the source,
copies into a private temporary file, compares SHA-256 and verifies the copied
archive before atomic no-overwrite publication. Use absolute paths and distinct
private directories; transfer the immutable snapshot, not a live changing DB.
These tools do not encrypt, authenticate provider origin, independently attest a
remote copy, back up secrets or in-memory paper accounts, or handle off-host
transport. An owner/root attacker can alter both data and local hashes. Recovery
needs independent controlled storage, encryption/key custody, retention and a
hosted restore drill.

`test_phase4bi4r_recovery.py` creates a **mock** Binance fixture containing two
observations, one raw receipt and two observation links; an online snapshot,
copy to a separate local directory and isolated restore passed integrity and
link checks. No-overwrite was verified. Exceptions and actual SIGKILL before
publication left no published partial backup or restore, and retry succeeded.
SIGKILL can leave private `.nexus-snapshot-*` / `.nexus-recovery-*` temporary
files; after confirming no operation is running, an operator must inspect and
remove those files. A kill after publication may leave a complete destination,
which must be verified rather than overwritten. This is **not** an independent
off-host transfer or disaster-recovery exercise; off-host recovery UNVERIFIED.

## Real provider acceptance and research boundaries

On 2026-12-05 supervised local bounded attempts used Binance BTCUSDT 1h closed
bars and Kraken BTCUSDT 1h recent bars, in a fresh temporary archive. Both
failed with `URLError`; direct bounded probes reported `SSLZeroReturnError`,
errno 6, TLS EOF before HTTP response. The Binance cursor did not advance;
the reopened DB passed SQLite integrity `ok`, with two failed attempts, zero
historical observations, zero raw receipts and zero receipt links. This is a
sandbox connectivity result, not proof either provider is down. No unrestricted
user-controlled acquisition host was available. Direct probe status is not
provider acceptance.

| Stage | Actual result |
|---|---|
| attempted | Binance BTCUSDT 1h, Kraken BTCUSDT 1h |
| connectivity / HTTP response | TLS EOF; no HTTP response |
| genuine response / raw archived / accepted | none / 0 / 0 |
| reopened records | 2 failed attempts, 0 bars; SQLite integrity `ok` |
| genuine instruments / accepted observations | 0 / 0 |
| verified coverage | 0; no provider-origin attestation exists |
| verified-real prediction resolution | 0; path not enabled |

Status now separates recorded attempts, unverified receipt/link counts and
unverified coverage. Those counts can include fixtures, duplicates and injected
transports; they are not a health check or genuine-data proof. Archive research
results explicitly mark verified-real eligibility false. Existing tests exercise
provenance labels, synthetic exclusion, conflict handling, later elapsed
outcomes, legacy exclusion and immutable reevaluation using fixtures only;
they cannot establish provider identity or a real resolution. No forecast is
forced when evidence is insufficient, and no paper order is created by archive
research. Continue only with a user-controlled unrestricted host, supervised
provider access, immutable raw capture, independent origin/clock verification,
coverage and conflict checks, reopen/resolve, and an actual independent recovery
drill before claiming acceptance. No new providers or asset classes were added.

## Reproduction and limitations

Final local run: **196 tests passed**, `python3 -m compileall -q nexus_ai
scripts tests` passed, `git diff --check` passed and `python3 -m pip check`
reported no broken requirements. Bandit 1.9.4 returned exit 1 with the six low
findings listed above. Re-run `python3 -m unittest discover -s tests` and the
commands above after changes. Local verification:
`python3 scripts/verify_archive.py ARCHIVE`. The test acquisition transport is
injected by design; successful mocked responses are not genuine data. SQLite
triggers and local hashes are not protection from the database owner. The local
server is not production hardened, real-data provenance remains unverified,
recovery is not off-host and hosted staging has not been exercised.
