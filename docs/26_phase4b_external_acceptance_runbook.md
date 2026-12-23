# External provider and independent recovery acceptance runbook

> Current status: external acquisition and independent off-host recovery are
> BLOCKED; see `28_phase4b_final_acceptance.md`. The sandbox clock must be
> independently verified before live acquisition. BTCUSDT/XBTUSDT is quoted in
> USDT, not USD, and is not evidence that USD and USDT are equivalent. The
> instrument registry presently does not list Kraken as a research-eligible
> source; the corrected eligibility gate therefore fails closed for Kraken
> until its mapping is independently verified and deliberately reconciled.

This runbook is preparation, **not evidence of a completed acceptance**. The
2026-12-05 sandbox BTCUSDT attempts to Binance and Kraken failed with URLError /
SSLZeroReturnError errno 6 TLS EOF before HTTP; 0 responses, 0 receipts and
0 observations were archived. Do not use a proxy, mocks, replay, generated bars,
or a health-only response as genuine acquisition. No unrestricted host or
independent destination was supplied. Phase 4B and verified-real scoring remain
incomplete. Do not start Phase 5 or enable live execution or model promotion.

## Scope, trust and evidence

Use a user-controlled host with accurate UTC clock, a supported Python, this
exact checked-out commit, TLS system roots, authorized provider access, permitted
retention rights and restricted network egress. Use an independent reviewer,
not the operator alone, to check the process, host, DNS and TLS chain against
provider-published endpoints. The Binance endpoint is
`https://api.binance.com/api/v3/klines` (BTCUSDT, `1h`); the Kraken endpoint is
`https://api.kraken.com/0/public/OHLC` (XBTUSDT, interval 60). Kraken's recent
OHLC window is limited, not unlimited historical backfill. Check current
provider terms, region restrictions, symbol mapping, rate limits and clock.
Record actual TLS peer certificate/hostname/chain, trusted root, time and
reviewer's independent checks securely. A valid system TLS connection attests a
host only within the host's DNS/CA trust and operator control; it is not a
provider signature, and a local database/receipt can be fabricated by its
owner. The code does not implement independent provider-origin attestation and
there is no enabled verified-real-data scoring path.

Make a private directory (`umask 077`, `mkdir -m 700`), keep credentials out
of command lines, reports, logs and Git, and use absolute paths. Keep an
independent immutable copy of console output, reviewer notes, software commit,
UTC start/end, host/destination identities and event timeline. Record each
step's exit code. Redact credentials without altering evidentiary content.
SHA-256 from a compromised host is not independent attestation. The JSON tool
below deliberately reports all observations and transport claims as
**UNVERIFIED**, even when its local consistency exit code is zero.

## 1. Acquisition and restart on the external host

The following examples are operator-run; set `WORK` to your private absolute
folder, `START` and `END` to hour-aligned UTC ISO timestamps in the past, e.g.
`2026-01-01T00:00:00+00:00`, covering at least 140 contiguous closed hours for
a research/resolution exercise. For research, choose the most recently closed
window; stale data will be rejected. Use a **fresh archive** and keep `END` no
later than the actual UTC hour. Keep rate limits and monitoring in view.

```sh
umask 077
export WORK=/absolute/private/directory
export START=YOUR_INCLUSIVE_UTC_HOUR
export END=YOUR_EXCLUSIVE_UTC_HOUR
python3 -m nexus_ai.backfill --db "$WORK/archive.db" --instrument BTCUSDT.SPOT \
  --start "$START" --end "$END" --page-hours 60 --pause-seconds 10
```

To exercise interruption, deliberately terminate between committed pages after
a `PENDING` output, record the signal/time and the last `next_ts`, reopen the
database and rerun **the identical command**. Confirm the same deterministic
job ID resumes from the stored cursor, no gaps are skipped and the final cursor
matches the requested end. If it fails or you cannot intercept it, record that
stage as NOT TESTED; do not infer a restart from a complete first run. A
stopped process may leave SQLite WAL files; let SQLite reopen/recover before
creating a snapshot. An HTTP 429/5xx is not acceptance; respect Retry-After
and do not retry before the indicated delay. Other failures, empty results,
partial windows and unsupported instruments remain failures.

Only once one initial provider has passed the full acceptance gate, consider
any further provider. To separately assess Kraken on another fresh archive:

```sh
python3 -m nexus_ai.kraken_capture --db "$WORK/kraken.db" --instrument BTCUSDT.SPOT --count 120
```

`ACCEPTED_UNVERIFIED` means local shape checks only. Kraken is a bounded
one-shot capture, **not a resumable cursor backfill**. Record this limitation;
do not present a Binance cursor restart as Kraken restart coverage. Kraken
requires a later capture after actual time has elapsed to obtain later bars.
For Binance, repeat an overlapping but distinct range job and verify exact
observations are duplicates, with no altered original rows. A genuine conflicting
revision cannot be manufactured for acceptance: if the provider supplies one,
confirm conflict is recorded, the batch and cursor do not advance, and original
rows and immutable prediction outcomes remain intact. If no genuine conflict is
observed, mark that real-world case NOT OBSERVED; run the separate fixture
conflict tests only as engineering evidence.

Inspect job output and receipt metadata, actual request bounds/response
content types, timestamps, pair, OHLCV, missing intervals, conflict count,
receipt hashes, links and provider term compliance. `scripts/verify_archive.py`
recomputes timestamps, OHLCV/IDs and raw-to-link consistency but cannot prove
genuine origin, completeness, uninterrupted capture or tamper resistance.
Receipts and links have SQLite append-only triggers; the DB owner can bypass
them. Confirm new observations, not just an HTTP 200 or an accepted receipt
linked entirely to preexisting bars. Zero new persistent observations is not a
successful initial genuine acquisition.

## 2. Reopen, consistency and machine-readable evidence

Stop acquisition before snapshotting. The following creates a locally checked
snapshot and JSON report; do not use a changing live DB for file-hash comparison.
The backup utility requires `NEXUS_ENV=staging`, private absolute source and
separate no-overwrite destination paths. This environment flag only selects the
backup checks, not a hosted staging deployment.

```sh
NEXUS_ENV=staging python3 scripts/staging_backup.py "$WORK/archive.db" "$WORK/snapshot.db" > "$WORK/backup.json"
python3 scripts/verify_archive.py "$WORK/snapshot.db" > "$WORK/verify.json"
python3 scripts/archive_evidence.py --db "$WORK/snapshot.db" --provider binance --instrument BTCUSDT.SPOT > "$WORK/evidence.json"
```

For Kraken use `--provider kraken` and its corresponding snapshot. Review
`evidence.json`: request attempt count; endpoint/HTTP metadata, request and
receipt timestamps and hashes; accepted receipts; total/distinct links;
persisted bar count and range; cursor state; conflicts; SQLite integrity;
receipt-to-observation verification; prediction/resolution counts. Results and
lists are bounded to the latest 100 receipts/jobs and explicitly unverified;
check full DB for more. The tool returns **0 only for locally consistent,
nonempty linked data**, **1** for empty links or validation errors, **2** for
unreadable/invalid archive; all outcomes still say `NOT_ACCEPTED`. If a WAL is
present the file hash is null; a hash of a live DB main file alone is not a
consistent snapshot. Even on a snapshot, prevent concurrent modification while
hashing and verify. Reopen and repeat the report in a fresh process, compare
snapshot hashes and counts, and record actual exit codes separately. The
report is machine-readable local evidence, not a signed independent audit.

## 3. Archive-linked research and genuinely later resolution

The archive cycle uses **120 closed, contiguous, recent** bars by default and
may return `INSUFFICIENT_EVIDENCE` or `OBSERVING` instead of a candidate; these
are valid outcomes. Never force a prediction, relax gates or backdate a decision
to create apparent resolution. Use the operator-only local staging API for
`/api/predictions/archive/cycle`, record cutoff, prediction ID, exact entry
and information-set observation IDs, response and no-paper-order flag. The
API deliberately rejects a caller-supplied time. Alternatively, on a dedicated
private archive, the following operator CLI emits the lifecycle result as JSON
without accepting a caller-supplied clock:

```sh
NEXUS_ENV=staging python3 scripts/archive_research_evidence.py --db "$WORK/archive.db" --instrument BTCUSDT.SPOT --source BINANCE_PUBLIC --action cycle > "$WORK/cycle.json"
# Run only after the real horizon has elapsed and later observations were captured:
NEXUS_ENV=staging python3 scripts/archive_research_evidence.py --db "$WORK/archive.db" --instrument BTCUSDT.SPOT --source BINANCE_PUBLIC --action resolve > "$WORK/resolve.json"
```

The resolver scans all pending forecasts in the archive, not just the named
instrument; use a dedicated archive and inspect pagination/`has_more`. Exit 0
means the command ran, not that a forecast was created or resolved. Capture genuinely later bars
only after they have closed and been received, then run the operator-only
`/api/predictions/archive/resolve`; inspect the outcome observation IDs,
interval, source, conflict state, immutability on repeated resolve and reopen.
The default horizon is 20 hourly bars, so the exercise necessarily takes real
elapsed time and may remain unresolved. Compare all information-set/outcome
IDs to receipt links in the reopened snapshot, not merely aggregate counts.
Current source identity is not independently verified, every archive cycle
returns `verified_real_data_eligible: false`, and this system cannot yet claim
verified-real resolution even if the local lifecycle consumes the bars.
Record this as an explicit blocker, not a pass.

## 4. Independent recovery drill

Use a separate host or independently controlled destination with independent
credentials, access boundaries and encrypted storage, plus a separate isolated
restore host. Confirm identity, access permissions, encryption, retention and
key custody with an independent reviewer; a second directory on the same
machine is **not** off-host recovery. Transfer only the closed verified snapshot
via an authenticated encrypted channel (for example a reviewed SSH/SFTP
workflow using verified host keys). Keep the original, SHA-256 and evidence JSON
in independently controlled immutable storage. Do not transmit secrets in the
archive. Capture the source and destination identities and transfer exit codes.

On the isolated destination run the same checkout and, in a private directory,
run `scripts/staging_recovery.py` with `NEXUS_ENV=staging` to copy the received
snapshot to a **new** path. Its output is a machine-readable local transfer
report and it will not overwrite an existing destination. Run
`archive_evidence.py` and `verify_archive.py` on the restored file, compare
SHA-256, bar/receipt/link counts and sample every relevant prediction lineage
against the independently preserved source report. Open SQLite in read-only mode
and require `PRAGMA integrity_check` = `ok`. Verify raw payloads, their hashes,
links and acquisition provenance; matches show local consistency, not provider
origin. Test a deliberately interrupted transfer in an isolated test directory;
confirm no partial destination was published and retry, recording process exit,
time, stale temp file cleanup and final verification. A hard kill can leave a
private temporary file; after verifying no operation is active, inspect and
remove it. A complete destination already published must be verified, not
overwritten. If independent identity, transfer, restore or interruption is
missing, mark off-host recovery UNVERIFIED. In-memory paper account state and
secrets are not covered by this archive snapshot.

The JSON reports plus independent signed/timestamped operator/reviewer record
must capture every step, especially source and restored hashes, actual host
separation and time-delayed resolution. None of these preparations constitutes
an external acceptance or a claim of predictive performance.
