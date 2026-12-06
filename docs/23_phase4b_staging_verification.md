# Phase 4B increment 4 — staging and provider verification

**Partial and not deployed. Phase 4B remains incomplete; Phase 5 has not
started.** Baseline audit: `22_phase4b_staging_audit.md`. Code-under-test:
`8ebe6cad5b41185ddab74cba99c7fc48b64b8500`; this verification document is
committed subsequently. No credentials or hosted environment were supplied.

## Architecture and security boundaries

`NEXUS_ENV` has separate `development` (default), `staging` and `production`
names. Production deliberately refuses to start: it is not implemented.
Development retains the existing public-bind/optional-auth behavior for
compatibility and is **not secure for network exposure**. The staging profile
is fail-closed at process startup and binds only `127.0.0.1`. It requires two
distinct owner-only token files and separate persistent ledger and existing
archive files in absolute, owner-only directories; it rejects symlinks,
insecure permissions and same-file databases. It sets umask 077 before opening
the ledger. This POSIX-specific design assumes the service account, kernel,
local files, TLS trust roots and clocks are trustworthy.

In staging, `X-Api-Token` is mandatory for all accessible endpoints. Reader
can GET health, archive status and the two archive prediction views; operator
can additionally POST archive research cycle and resolution. Other endpoints,
including live routes, are denied. Acquisition is a separate explicitly
supervised **OS process**, not an HTTP API. The service checks that both the
local socket and client address are loopback, does not emit wildcard CORS,
rejects OPTIONS, bounds and validates JSON bodies, checks per-IP request
rates, and records sanitized role/path/authorization decisions in the ledger.
It never logs tokens, bodies, query strings or arbitrary paths. If this audit
write fails the staging request fails closed.

This is **not strong individual identity or a production security boundary**:
shared bearer tokens do not provide individual attribution, MFA, rotation
infrastructure, separate acquisition/backup roles, tamper-proof audit, or TLS.
Audit records authorization decisions, not a complete outcome/security event
trail; rejected OPTIONS/rate-limit events are not durably audited. Local users
able to impersonate the service account or root can bypass these controls.
The staging web UI is not exposed: the narrow GET allowlist requires headers
and does not serve static dashboard files. Use the status API locally, or only
through a separately reviewed private authenticated gateway that supplies
identity/MFA, TLS and access controls. Do not publish the loopback service,
forward it to an untrusted network, or assume token authentication alone is a
production authorization design. An independent security review is outstanding.

Archive status reports attempt history, raw response and observation counts,
conflicts, job backlog, approximate gaps and unavailable instruments. It reports
`last_genuine_acquisition: null`, verified observation count zero, and integrity,
backup and restore status UNKNOWN/NOT_RUN; there is no independent attestation
or durable backup-monitoring service. These fields are deliberately not
inferred from successful mocks or provider-labelled historical rows.

## Deployment options and costs — no host chosen

| Option | Practical use | Cost and security limits |
|---|---|---|
| Existing private Linux machine | Single-account SQLite, supervisor and locally controlled network | No new hosting subscription if already owned; power, uptime, disk and external backups cost money; residential networks and sleep/reboot affect reliability. |
| Linux VPS/private VM | Persistent process, encrypted disk and private VPN or authenticated bastion | Recurring compute, storage, backup, monitoring and egress charges; operator must patch, firewall and administer it. A VPS is not automatically private. |
| Cloud VM/container | Private network, managed key service/monitoring and persistent volume | Usage-based compute, disks, egress, logging and backup; service limits, restart semantics and IAM add complexity. SQLite needs a durable single-host volume, not ephemeral container storage. |
| Managed database and object storage | Potential longer-term multi-writer/off-host operations | Additional fees, credentials, migration and recovery work; current code has no verified managed-database migration. |

No current vendor price or provider licence was independently obtained from a
suitable host, so exact amounts are **unverified**; obtain written quotes for
compute, persistent storage, encrypted off-host backup, egress, monitoring and
market-data entitlement/retention before choosing. Free tiers can change or
expire. No staging provider, network or cloud account was provisioned.

## Reproducible private setup and operation

Perform only on a separately administered, permissioned POSIX host after
reviewing provider terms, geographic access, approved outbound HTTPS and disk
capacity. Run as a dedicated non-root service account; use full-disk encryption,
a firewall that denies inbound access, clock synchronization, approved private
remote administration with MFA, and an external supervisor and alerting.
Set `umask 077` and create an absolute, canonical directory with mode 0700
owned by that service account. Provision two **independent high-entropy random**
reader/operator tokens (43–256 printable ASCII characters) as separate 0600
files in that directory, using a secure secret manager or OS-protected files;
do not put token values in source, logs, shell history or process arguments.
These are shared role secrets, not per-person identities.

Create or migrate a **copy** of an existing archive in a separate 0600 SQLite
file under the private directory; back up and verify first. The existing
`HistoryStore` and capture modules add their tables/triggers with `CREATE IF
NOT EXISTS`; they do not rewrite old observations or authenticate pre-existing
records. Test migration and restore on a copy before using valuable data.
Set `NEXUS_ENV=staging`, `NEXUS_DB` to a different absolute private ledger
path, `NEXUS_HISTORY_DB` to the existing archive, and
`NEXUS_STAGING_READER_TOKEN_FILE` and `NEXUS_STAGING_OPERATOR_TOKEN_FILE` to
the token file paths. `python3 -m nexus_ai.server` then binds loopback only.
The HTTP service has no built-in TLS; do not reverse-proxy it until a private,
authenticated, MFA-protected gateway and authorization model are independently
reviewed. Token files must remain readable by the service account; invalid or
missing files deny access. Restart after configuration changes and use a
supervisor; stopping during an acquisition page leaves the previous committed
cursor available for retry. SIGTERM/process-kill behavior has only been tested
through simulated transaction interruption, not a hosted reboot test.

For snapshots, use a **new** protected destination on a separate volume:
`NEXUS_ENV=staging python3 scripts/staging_backup.py /private/archive.db
/private/backup/snapshot.db`. The tool refuses overwrites, creates an owner-only
file, uses SQLite online backup and reopens it for integrity/receipt checks.
It does not encrypt, transfer off-host, prove a recovery under a different OS
identity, or record a durable last-backup/restore timestamp. Encrypt and transfer
backups using separately configured systems, control keys outside the DB, test
restoration on an isolated host and monitor results. Existing
`HistoryStore.backup` still allows overwriting and should not be used with an
existing destination. No external recovery service was configured here.

## Supervised real-provider evidence procedure

1. Confirm current Binance/Kraken terms, geographical permissions, spot-pair
   identity, symbol conventions, UTC hourly semantics, retention rights and
   rate limits. Do not substitute one venue's prices for another. Confirm
   time synchronization, private database permissions, quota/disk budget,
   backups and no replay fallback. The public paths need no provider secret.
2. With an operator's approval, select a small **already closed** UTC range.
   Run `python3 -m nexus_ai.backfill --db /private/archive.db --instrument
   BTCUSDT.SPOT --start <UTC-START> --end <UTC-END>`; the range is [start,end).
   Run `python3 -m nexus_ai.kraken_capture --db /private/archive.db --instrument
   BTCUSDT.SPOT --count 2` for Kraken's recent window. The Kraken parser requires
   the explicitly mapped result key and fails closed on a different key, gaps,
   malformed/stale bars or unavailable windows. Kraken full backfill is not
   implemented. ETH can be attempted only after BTC is assessed. The CLI uses
   system CA validation and fixed HTTPS endpoints, disables redirects and proxy
   inheritance, limits response reads, retries 429/5xx only within a small
   budget and records status for responses; coordinate a provider-wide budget
   externally. Timeouts and other failures require a deliberate retry. Do not
   schedule an aggressive automatic restart that ignores Retry-After.
3. Inspect the persisted job and acquisition attempts. `ACCEPTED_UNVERIFIED`
   or a locally recorded HTTP 200 is **not independently verified origin**.
   Inspect `backfill_receipts`, `backfill_transport_receipts`,
   `backfill_receipt_observations` or `kraken_capture_receipts` and
   `kraken_capture_links` for endpoint, request/receipt time, status, raw hash,
   normalization version and observation links. Failed network attempts have
   no response body or HTTP status. Invalid provider bodies are rejected; when
   available and within bounds they are retained without accepted links.
4. Stop and reopen the database, run `python3 scripts/verify_archive.py
   /private/archive.db`, inspect nonzero accepted response and linked-bar
   counts, validate actual pair/timestamps/OHLCV/coverage, duplicate/conflict
   status and compare with independently obtained provider evidence. Test a
   protected snapshot and isolated restore. Store logs and review outside the
   collector's control. Do not report verified coverage if these checks fail,
   the data is simulated or the independent review is absent. The current
   application has no attestation workflow and continues to classify results
   as unverified historical even after local consistency checks.

Binance request metadata, raw bytes, HTTP status, normalization version,
observation IDs and cursor advance commit atomically for accepted pages. Old
Binance receipts without transport metadata remain valid legacy records, not
retroactively attested. Kraken captures recent closed hourly bars, stores raw
response/status and links in the same transaction; its existing legacy worker
still does not save linked raw responses. Both use local receipt clocks and
injectable transports, and a response can be forged by someone controlling the
process or DB. Source identity and genuine status cannot be established merely
by a hash or HTTP result. No retention/deletion policy or signed external
chain of custody is implemented; storage and market-data rights must be reviewed.

## Actual provider and recovery evidence

On 2026-12-05 the new Binance BTCUSDT two-hour HTTPS backfill and new Kraken
BTCUSDT OHLC capture were actually attempted from this restricted sandbox.
Both failed with `URLError`, caused by `SSLZeroReturnError` errno 6, `TLS/SSL
connection has been closed (EOF)`. No HTTP response was received. Binance job
remained FAILED at its original cursor; both failures were recorded. No
provider outage is inferred from this sandbox's outbound policy.

The database was closed and reopened: **0 accepted bars, 0 Binance receipts,
0 Kraken receipts, 0 linked observations**. `scripts/verify_archive.py`
reported SQLite `integrity_check: ["ok"]`, zero checked receipts and links,
and no errors. This is an empty consistency check, not proof of real market
acquisition, real coverage or successful provider connectivity. A no-overwrite
owner-only local snapshot of that empty failed-attempt archive was reopened and
passed the same check. No off-host backup, external restore, real observations,
or independently verified BTC/ETH coverage was demonstrated. Fixture tests
that link/restore mocked bodies are expressly not market evidence.

## Verification, findings and remaining work

* `python3 -m unittest discover -s tests`: **184 passed**, with inherited
  unclosed HTTP socket ResourceWarnings. New mocked tests exercise role and
  request denial, token-file permissions, loopback bind, sanitized audit,
  no-overwrite snapshot, Binance HTTP retry/timeout/body bounds and metadata,
  Kraken raw receipts, wrong-pair/gap rejection, interruption, duplicate,
  restart and restore. These are local tests, not deployment acceptance.
* `python3 -m compileall -q nexus_ai scripts tests`, `git diff --check`, and
  `python3 -m pip check` passed. No npm project or configured separate
  Python build/lint system exists. Bandit was installed outside the repository
  and `python3 -m bandit -r nexus_ai scripts` exited 1 with **12 findings**:
  1 high, 4 medium, 7 low. The high is existing MD5 deterministic replay seed,
  not a credential hash. Medium findings include the development server's
  all-interface bind, generic legacy URL opener, SQL construction in the
  archive ID placeholder list and fixed table-name loop. The latter use bound
  values/fixed names, but require independent review. Low findings include
  non-cryptographic randomness and apparent boolean password false positives.
  This scan is not a security certification; findings were not suppressed.
* Staging HTTP authorization blocks live routes; existing paper-only execution
  and promotion locks remain in place. Synthetic and unverified historical
  forecasts remain excluded from verified-real performance. Older development
  routes retain their separate labelled replay behavior and must not be exposed.
* Open blockers: independently secured hosting and MFA/IAM; protected remote
  logs/secrets, TLS/private networking and penetration review; genuine provider
  data and response/receipt confirmation from that host; independently reviewed
  instrument identities, calendars, data rights and historical completeness;
  Kraken historical backfill; coordinated retries/rate budgets and supervised
  restart; off-host encrypted backup and real restoration; verified-source
  attestation, monitoring, legacy lifecycle integration and independent OOS
  validation. The next asset class must wait for actual BTC/ETH evidence and a
  separate mapping/calendar/licensing review. No market-performance claim.
