# Phase 4B prediction integration — audit and plan

Baseline 2026-12-05: branch `arena/74bfeb06-dy-trades`, HEAD
`62be295f8fca6586b7ab80779af4f7e005fc53b1`, clean worktree, 146 Python tests
passed. Reviewed `15`, `16`, `17` plus engine, store, archive, worker, separate
ledger, models/metrics, accounting, statistical diagnostics, API/dashboard.
Existing server tests emit socket ResourceWarnings.

## Actual integration points and risks

* `/api/cycle-v2` creates candidates from in-memory failover/replay bars and
  saves legacy predictions in `Store`; the original OHLCV are not archive IDs.
  `/api/predictions` returns this legacy ledger; its resolver does not load
  the archive. Legacy outcome histories must be preserved, not relabelled.
* `PredictionLedger` stores forecasts in the historical SQLite DB and resolves
  sequential same-source bars, but no engine route creates these forecasts,
  no API exposes them, and it has no immutable re-evaluation history. Its
  timestamps and source labels do not independently attest provider identity.
* `AcquisitionWorker` writes hourly BTC/ETH spot to `NEXUS_HISTORY_DB`; it
  does not schedule outcomes or fetch full history. Source failover does not
  prove equivalence. Source conflicts are rejected, not versioned. Only 24/7
  spot is safely supportable without an exchange calendar. Other instruments,
  halts, closures, and disputed/corrected bars must remain unresolved rather
  than inventing a schedule. The provider classification HISTORICAL means
  unverified provider-labeled data, not verified market data.
* Existing performance code can mix labels and treats small samples as scores;
  isolate archive cohorts by source and classification, include sample sizes,
  hide skill conclusions, and do not count unsupported or disputed results.
  Statistical diagnostics remain discovery-set diagnostics, not OOS proof.
* Paper accounting exists but paper fills lack archive IDs; avoid changing
  execution functionality as part of this research lifecycle. No real orders
  and promotion must remain disabled. API authentication/CORS/TLS remain
  inadequate for public deployment.

## Staged change

1. Add explicit archive-first research cycle using the existing candidate and
   verifier on a contiguous, point-in-time archive snapshot; make archived
   predictions immutable/idempotent and exclude stale, missing, future or
   unsupported data. Preserve the legacy workflow separately, clearly labelled.
2. Expose archive prediction listing and archive-backed resolver via HTTP;
   keep the original resolution records and evidence, fail closed on gaps,
   corrections and unknown calendars, and never automatically switch sources.
   Add correction/re-evaluation only with explicit provenance and an audit trail;
   never rewrite original predictions or resolutions.
3. Produce cohort-separated performance/backlog reporting and dashboard.
   Preserve all failed forecasts and require a minimum sample for descriptive
   metrics; label synthetic and unverified datasets and method explicitly.
4. Negative/integration/restart/backup/API tests, regression and actual local
   API verification; inspect live and promotion locks, document limitations,
   push verified work. No synthetic outcome may be reported as market skill.

The Python stdlib-only repository has no `package.json` or npm lockfile.
Requested commands were attempted: `npm ci` exit 1 (no lockfile), `npm test`,
`npm run check`, `npm run build` exit 254 (no package.json). No Node project
should be invented merely to make these commands pass.
