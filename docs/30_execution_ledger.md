# Durable engineering execution ledger

Objective: preserve the paper-only platform, legitimately satisfy Phase 4B
acceptance, and discover and implement Phase 5 only to the extent supported by
the actual specification and dependency constraints. Never invent evidence or
weaken acceptance. This file is execution state, not proof of acceptance.

Repository: `jamesrudh-arch/DY-TRADES`; branch `arena/74bfeb06-dy-trades`;
starting HEAD and fetched origin `3564698bce9fafcce919d25bf323feb0ba37cac9`,
0 ahead/behind, initially clean. Latest commit: obtain the authoritative value
with `git rev-parse HEAD` (this ledger cannot embed its own commit hash).
Current phase: 4B incomplete. Current workstream: independently verifiable
acceptance prerequisites; local safety and regression work has been executed.
No live execution or model promotion authorized.

| Workstream / objective | Status | Implementation and evidence | Defects / dependency | Next action |
|---|---|---|---|---|
| Repository and PR identity | verified | `gh repo view` public repo, default main. An all-state listing was empty at the start of this continuation; the user authorized and we opened PR #1 from this branch to main. | PR describes incomplete acceptance; it must not be merged on a false completion claim. | Verify PR and Git synchronization after push. |
| Persistent execution | active | This ledger created before substantial implementation and updated at milestones. | Keep updated with actual outcomes, not planned claims. | Update after full regression and Git operation. |
| Bandit and security | verified | Fresh Bandit scan: original five LOW remain; original explanations in `29`. No suppressions. Risk input review found NaN cash, invalid mode and mismatched instrument could bypass some gate checks; boundary now fails closed. | Findings need independent adjudication, no independent reviewer supplied. Local tests are not independent. | Review complete scan and secure independent adjudication. |
| Genuine provider data | externally blocked | Previous TLS EOF and outbound allowlist documented in `29`; github, pypi, npm are reachable time-diagnostic hosts, not market feeds. | Exchange hosts excluded by environment. GitHub Actions permissions/self-hosted runners API returned 403; no existing workflows returned. No approved unrestricted provider host. Zero verified observations. | Do not repeat known restricted endpoint failures or use unauthorized routes; continue independent work. |
| Independent off-host recovery | externally blocked | Local fixture restore only. GitHub repo is public and cannot be used as secure backup for private data; runners API not accessible. | No separately administered authorized storage and isolated recovery host supplied. | Require actual authorized destination and recovery host; no local copy as independent evidence. |
| Clock trust and timestamp safety | externally blocked | `scripts/clock_diagnostics.py` queries three fixed certificate-validated HTTPS endpoints; evidence records untrusted Date headers. `chronyc tracking` says `Not synchronised`, stratum 0; local source PHC0 unusable. Acquisition now detects wall/monotonic discontinuity during fetch, latches stop and skips resolution; deterministic tests cover forward/backward steps and transport failure. | Headers may be cached, cannot prove accurate, independent or synchronized time. A per-fetch guard cannot detect fixed offset, steps outside its window or authenticate clock; latches only in worker memory. | Obtain independently attested clock; guard and diagnostics do not establish trust. |
| Browser and regression | verified | Actual sandboxed Chromium at 390x844 locally passed authentication, DOM injection, lock, delayed responses, mock 503/empty and loading checks. Added loading/error UI. Targeted dashboard suite: 5 passed. | Not iPhone hardware, hosted environment, all browsers or penetration test. | Retain evidence and repeat tests after any subsequent change. |
| Phase 4B acceptance | externally blocked | Earlier acceptance report `29`; fixes and evidence here do not resolve prerequisites. | Independent review, genuine provider data, independent off-host recovery and trusted clock not established. | Continue independent work; do not close without evidence. |
| Phase 5 discovery | verified | Original `docs/blueprint_source.html` rows 5–10: Phase 5 is a permanent paper engine using live feeds, simulated execution, cohort comparison and recovery; runs continuously through reconnect/restart, records every event, fees/spread/slippage and supports zero trades. `docs/13` says only consider a pilot after prerequisites, paper-only. | Existing `PaperEngine` has modelled execution and in-memory accounts/orders; `Store.save_order` persists an order snapshot, not atomic durable account state or every event. No genuine feed or verified continuous restart/reconnect. | Keep traceability and exact gaps in final evidence; no claim of complete Phase 5. |
| Phase 5 implementation | active | Local transactional paper event/snapshot journal, order state and kill-switch recovery are now integrated with `NexusEngine`; see continuation milestone below. | No genuine provider feed, independently controlled recovery, verified clock, complete event coverage or observed continuous pilot. | Verify limitations and complete remaining work without claiming acceptance. |
| Git and final delivery | active | Work stays on current branch; PR #1 opened at user request. | Do not commit secrets or temporary infrastructure. | Finish full regression, inspect complete diff, commit, push and verify. |

Resume: read this ledger and `docs/29_phase4b_closure_independent_verification.md`,
verify actual Git state, then execute the first nonblocked next action. Do not
repeat established provider failures or call a local copy an independent host.

## Executed milestone and acceptance matrix

This is a continuation of `29`, not a revision of historical evidence. Full
current test output and complete Bandit JSON are in
`docs/evidence/phase4b-continuation/`. Results below refer to this working tree;
fixtures and local observations are not independent or real-market evidence.

| Requirement | Acceptance | Executed result and limitation |
|---|---|---|
| Security regression / input validation | PASSED | New risk-boundary tests reject NaN/inf/boolean or overflowing numeric values, negative exposures, malformed IDs/modes/order types, missing limit/stop prices, mismatched quote instrument and naive/invalid quote timestamps; failed checks do not consume the order ID. Existing paper and risk tests pass. The paper simulator still assumes callers use the risk gate. |
| Bandit clean scan | FAILED | Bandit 1.9.4 exit 1, five LOW: B311 `market_data.py:145` and `stat_validation.py:116` (HIGH confidence), B105 `verification.py:88,118,127` (MEDIUM confidence). Zero errors, zero skipped tests, zero `nosec`. Full JSON retained. Seeded replay and bootstrap require deterministic non-secret randomness; `pass` keys are booleans/None, not secrets. The portfolio gate was fixed in `29`; fundamental/macro and deferred risk semantics still require independent review. No exclusions or scanner suppressions. |
| Independent security adjudication | NOT VERIFIED | This session's source review and local test results are not an independent reviewer or penetration test. |
| Provider acquisition, valid genuine observations and verified coverage | BLOCKED BY EXTERNAL AUTHORIZATION | No unrestricted user-authorized acquisition host available; provider hosts are outside sandbox outbound policy. GitHub runners/permissions endpoints returned 403 and no existing workflows were listed. No circumvention. Earlier TLS EOF was pre-HTTP; cause remains uncertain. Actual genuinely verified count: zero. |
| Independent off-host recovery | BLOCKED BY EXTERNAL AUTHORIZATION | No separately administered secure destination or isolated recovery host authorized or available. Local mock backup and restore tests remain local fixtures; public GitHub is not private backup storage. |
| Trusted clock / authenticated synchronization | NOT VERIFIED | Three successful fixed-endpoint HTTPS HEAD samples at GitHub, PyPI and npm give only coarse, potentially cached Date headers. Chrony reports stratum 0, `Not synchronised`, and PHC0 unreachable. No authenticated synchronization or independent clock calibration. The mismatch between session date and sandbox wall date is not explained. No historic timestamp changed. |
| Detection of a clock step during worker acquisition | PASSED | Local deterministic tests include both directions, transport exception, invalid monotonic and naive clock. Worker latches and stops rather than fall back, write that attempt's data or resolve predictions. It cannot detect fixed offsets, steps outside fetch windows, or clock faults in other components; earlier successful instrument writes are not rolled back. A failed-attempt timestamp after a clock fault is itself untrusted. Restart clears the in-memory latch; an operator must investigate before restarting. |
| Local unit/integration, persistence, security and actual browser | PASSED | Full suite 219 passed, 0 failed, 0 skipped, 11.021 seconds on this host. Chromium 143.0.7499.0 ran sandboxed with web security enabled. Mobile-sized 390x844 viewport, auth/role, real local API, hostile fixture, loading, mock empty/503, lock and delayed response checked; 0 page errors and unexpected console errors, 3 expected HTTP denials. Not a hardware iPhone test, hosted staging or independent penetration test. |
| Public deployment / live orders | NOT APPLICABLE WITH JUSTIFICATION | Not authorized or attempted. Paper-only and model-promotion locks retained. |
| Phase 4B acceptance | BLOCKED BY EXTERNAL AUTHORIZATION | Genuine provider and independent recovery prerequisites remain unavailable; independent reviewer and trusted clock evidence also missing. Local test success does not close Phase 4B. |

Exact commands:

```sh
LD_LIBRARY_PATH=/tmp/dy-nss-src/dist/Linux6.1_x86_64_cc_glibc_PTH_64_OPT.OBJ/lib \
NODE_PATH=/tmp/dy-real-browser/node_modules:/tmp/dy-dashboard-js/node_modules \
DY_TEST_CHROMIUM=/tmp/chromium python3 -m unittest discover -s tests -v
PYTHONPATH=/tmp/dy-security-tools python3 -m bandit -r nexus_ai scripts -f json -o docs/evidence/phase4b-continuation/bandit.json -q
python3 scripts/clock_diagnostics.py
chronyc tracking
chronyc sources -v
python3 -m compileall -q nexus_ai scripts tests
node --check static/dashboard.js
node --check tests/dashboard_browser.js
node --check tests/dashboard_security.js
python3 -m pip check
git diff --check
```

All except Bandit exited 0. Trailing whitespace was removed from the saved
`chronyc sources` output only. Clock diagnostics exit 0 means three HTTPS headers
were observed, **not** that time is trusted or synchronized. Test-only browser,
NSS and Bandit dependencies are temporary, not a production environment. Full
NSS source build previously failed at missing zlib headers after the browser's
required libraries were built; see `29`. On systems without optional browser
and jsdom packages the relevant tests may skip rather than constitute proof.

## Phase 5 traceability from the original blueprint

| Blueprint requirement (`docs/blueprint_source.html`, phase table row 5) | Existing implementation | Missing evidence or implementation | Acceptance |
|---|---|---|---|
| Virtual accounts consuming live feeds | `paper.py` accounts; replay/derived bars are explicitly labelled. | No independently verified provider feed; no genuinely observed continuous feed-driven paper pilot. | BLOCKED BY EXTERNAL AUTHORIZATION |
| Simulated execution, fees, spread, slippage | `paper.py` models bid/ask, impact, fees and partial fills; `test_nexus.py` and `test_phase2.py` exercise these locally. | Model assumptions are not real fills, and live-feed integration has not been verified. | NOT VERIFIED |
| Cohort comparison | In-memory account cohorts; archive reporting has fixture cohort tests. | Adequate independent time-aligned observations, durable account cohorts and independent comparison are not established. | NOT VERIFIED |
| Continuous operation through reconnect/restart, recovery, every event | Acquisition worker and archive recovery tests handle subsets; `Store` saves snapshots, not an atomic paper event ledger. | `PaperEngine` accounts, pending orders and idempotency are in memory and not recovered atomically. No independent off-host recovery or continuous live-feed run. | BLOCKED BY EXTERNAL AUTHORIZATION |
| Zero-trade operation | Decision and archive tests cover local NO_TRADE cases. | No genuinely connected continuous pilot. | NOT VERIFIED |

**Phase 5 acceptance: NOT VERIFIED.** Discovery identified the actual scope;
no permanent engine or pilot is claimed. Risk and clock safety fixes are
independent Phase 4B work useful to future integration, not Phase 5 completion.

## Next executable operation

Reinspect the complete staged diff and secrets, commit the tested work on the
current branch, push only that branch and verify the remote. At the next
session read the repository's actual HEAD and remote state rather than assuming
the starting commit above remains current. Further external verification
requires an authorized unrestricted acquisition environment, independent
security reviewer, separately controlled secure recovery destination and
isolated restore host, and independently verified clock synchronization.


## Continuation milestone: transactional local paper recovery

The earlier Phase 5 traceability table is historical. The following is new
local implementation evidence, not Phase 4B acceptance or a complete Phase 5.
At start branch and fetched remote both pointed to `67dfbed2f2d2f5cccbeb182463421da3d8a22231`;
tree was clean. At explicit user request, PR #1 was opened against `main`:
`https://github.com/jamesrudh-arch/DY-TRADES/pull/1`.

- `paper_journal.py` adds transactionally committed paper-state snapshots and
  ordered hash-chained events to the application's SQLite ledger. Account and
  position state, unrounded cash, orders, fills, pending latency, quote cursor
  and kill-switch state are recovered at `NexusEngine` startup. Updates to the
  order view and event snapshot share a transaction; mutations are applied to
  a copy and published in memory only after commit. A stale concurrent process
  fails closed. Risk IDs are repopulated from recovered orders.
- The current server's kill-switch handler persists the stop; restart tests
  exercise the real local server. The cycle lock serializes engine cycle
  execution in one process. Quote advancement rejects invalid, stale,
  conflicting and out-of-order quotes and ignores exact duplicates. Synthetic
  replay is still labelled and is not genuine market evidence.
- An actual subprocess constructed the real `NexusEngine`, risk-approved a
  synthetic fixture fill, exited abruptly after commit, and a fresh process
  recovered the identical state and rejected the duplicate ID. Other local
  tests cover rollback on a forced order-view write failure, abrupt process
  exit with an uncommitted journal write, local online SQLite snapshot restore,
  pending orders, duplicate/conflicting quotes, concurrent stale writers,
  journal tampering and persistent kill switch. This is local fixture-based
  recovery, not off-host or independent recovery.
- A database with legacy orders but no recoverable paper journal fails startup
  rather than inventing balances or silently resetting accounts; deliberate
  manual reconciliation is required. The in-memory default remains ephemeral;
  a persistent `NEXUS_DB` is required for restart recovery. Existing historical
  rows are not altered.
- The journal hashes detect accidental edits, not a malicious database owner,
  and each event currently stores a full state snapshot; storage growth and
  startup verification cost have not been benchmarked at scale. The caller
  must still perform deterministic risk approval before `paper.submit`; direct
  use of the standalone simulator does not enforce that contract. The separate
  existing analysis/acquisition ledgers are not transactionally combined with
  paper events. No claim is made that every event in the product is journaled.
  A stop prevents new submissions after acknowledgement; existing pending
  orders are not automatically cancelled. Paper simulation is not exchange
  execution.
- Outstanding: independently verified genuine source and trusted time,
  continuous live-feed-to-paper pilot, complete auditable event coverage,
  performance/cohort validation, scalable journal, and independent off-host
  recovery. Phase 4B and Phase 5 remain incomplete.

A supervised `python3 -m nexus_ai.paper_monitor` process now composes the
existing non-synthetic acquisition worker with archive research on separate
persistent databases, with bounded scheduling and graceful stop. It records
sanitized monitor outcomes and always returns NO_TRADE/no order because origin
and time are unverified. It does not establish a live feed, provider identity,
continuous verified paper execution or independent recovery. Integration tests
use only a deliberately labelled mock provider and check failure, recovery,
reopen, zero orders and absent exception text. Poll interval is at least 60
seconds; no web acquisition endpoint was added. An operator must supervise the
process and ensure private database permissions; it is not automatically run.

Local synthetic performance observation: 100 quote-advance journal events took
0.104269 seconds, and reopening/verifying 101 total events took 0.000863 seconds
in this sandbox; SQLite file size 147456 bytes. This tiny single-run measurement
is not a production throughput, scaling or latency guarantee.

Verification for this continuation: `LD_LIBRARY_PATH=/tmp/dy-nss-src/dist/Linux6.1_x86_64_cc_glibc_PTH_64_OPT.OBJ/lib NODE_PATH=/tmp/dy-real-browser/node_modules:/tmp/dy-dashboard-js/node_modules DY_TEST_CHROMIUM=/tmp/chromium python3 -m unittest discover -s tests -v` exited 0: 230 passed, 0 failed, 0 skipped (including real local Chromium). Complete output and the complete Bandit JSON are in `docs/evidence/phase5-paper-local/`. Bandit 1.9.4 exited 1 with the same five LOW findings and zero scanner errors. `compileall`, JavaScript syntax checks, `pip check`, and `git diff --check` exited 0.

Next executable work: preserve and verify this milestone on the existing PR;
then improve the continuous controller's integration and event coverage using
labelled fixtures only until a separately authorized genuine source, trusted
clock and independently controlled recovery host are available. There is no
automatic agent continuation or claim of activity after this session ends.

## Continuation milestone: paper risk boundary and execution capabilities

The preceding statement that the durable facade relies on caller risk approval
is superseded for **new** submissions. The standalone `PaperEngine` remains a
low-level simulator and does not enforce its own approval. `DurablePaperEngine`
now evaluates the configured deterministic risk gate from the journal's
current account state before submission, writes the approval with the paper
order, journals rejected checks, and restores duplicate IDs after restart.
Both engine cycles use the boundary. Missing, invalid, or non-finite marks for
an open position fail closed rather than using a static start price or silently
omitting exposure. Portfolio-fit validates candidate, positions, marks, limits
and finite aggregate exposure; zero-quantity positions do not require marks.

A persisted kill switch blocks quote-driven fills as well as new submissions;
reset requires explicit confirmation. As a conservative temporary substitute
for pending-order exposure reservations, the journal refuses new orders for an
account with outstanding orders. Before quote-driven advancement it rechecks
remaining order risk using the latest supplied marks, and refuses to advance
legacy multiple-outstanding-order accounts until reconciled. This does not
cancel pending orders on stop, and mark values are caller-supplied rather than
independently authenticated or freshness-verified. Existing standalone
portfolio analytics still use start-price defaults; the validated portfolio-fit
path does not. The gate estimates notional at the quote midpoint and does not
reserve for final slippage and fees; conservative post-fill limit/cash
verification and robust mark provenance remain unfinished. Working/partial
order lifecycle coverage is incomplete. The new behavior is not authorization
to enable live orders or a verified live-feed paper pilot.

Local tests cover direct durable-facade risk rejection and journaled verdicts,
missing cross-asset marks, invalid numeric inputs, pending-order reservations
conservatively blocked, adverse quote recheck, stop/reset, rollback, duplicate
IDs, and real local process restart. A bounded background verification command
ran a targeted safety cycle followed by a full regression cycle and exited 0;
this demonstrates only a finite local task, **not** autonomous engineering or
cross-session continuation. Final verification after subsequent edits: full
suite 236 passed, zero skipped, including local real Chromium (sandbox and web
security enabled; 3 expected denials, no unexpected console or page errors).
Full output and Bandit JSON: `docs/evidence/phase5-risk-boundary/`.
Bandit exits 1 with **seven LOW findings and zero scanner errors**: the original
five remain, plus two new B105 warnings on the boolean `pass` field in the
new fail-closed returns. These fields are verdict booleans, not credentials;
no independent review or suppression is claimed. Compileall, dashboard JS
syntax, pip check and git diff --check succeeded. The risk and time safeguards
are locally verified only; Phase 4B and Phase 5 acceptance remain incomplete.

### Automatic-continuation capability investigation

The current branch and existing PR #1 were verified before this milestone. A
real delayed subprocess survived a tool return, produced its delayed message,
and was stopped. A second bounded process ran two verification cycles and
exited. Neither can initiate agent engineering work or demonstrate continuation
across a session boundary. The available tool interface exposes no agent-loop,
scheduler, or session-resume control, and execution limits are not published
in this environment. The workspace snapshot excludes running processes.
System and user systemd buses were unavailable; `crontab`, `at`, `tmux`,
`screen`, and `supervisorctl` were absent. The repository had no GitHub Actions
workflows and the Actions permissions endpoint returned 403, so availability
of hosted Actions cannot be inferred. No autonomous continuation was set up or
claimed. A supported Arena resume/scheduling feature, if supplied by the
platform, or an explicitly authorized external agent runner in infrastructure
controlled by the user would be needed to establish such continuation; a
ledger, PR, finite subprocess, or test workflow alone is not one.

**Next operation:** Verify the current commit and remote before continuing.
Prioritize conservative post-fill checks including fees and modeled slippage,
pending reservations/order lifecycle, market mark provenance and freshness,
and real acquisition-to-paper integration that stays NO_TRADE until evidence
is valid. Continue independent work while real provider observations, trusted
clock, independent security review and independently controlled recovery host
remain blocked. Do not claim those external acceptances from local tests.

## Phase 4B final-closure order: latest verification

Current acceptance decision and evidence-to-requirement mapping are in
`31_phase4b_closure_order_results.md`. Phase 4B remains **NOT COMPLETE**.
This execution corrected a fundamental/macro assessment that was previously
unconditionally marked assessed, made the risk-pending report accurate, and
extended process-local clock-jump checks across acquisition cycles, before
resolution and before monitor research. Regression tests cover those cases.

Full local suite: 241 passed, zero skipped, including real sandboxed Chromium
and restart tests. Bandit: six LOW, zero scanner errors, exit 1; one of seven
starting warnings disappeared because the unconditional assessment was
replaced by actual validation, not a suppression. A locally run independent
static-analysis tool (Semgrep OSS, 106 selected rules) found zero matches;
it is not an independent security review. Complete scan/test output and fresh
chrony/DNS/TLS environment diagnostics are in
`docs/evidence/phase4b-final-closure-order/`.

The only listed repository collaborator and authenticated PR author are the
same GitHub identity; no PR reviews were reported, and GitHub code scanning
and Actions runner/permissions APIs returned 403. No independent reviewer,
permitted source network, synchronized authenticated clock, independently
controlled backup destination or separate restore host was available. These
are external acceptance dependencies, not conditions a local fixture or this
ledger can satisfy. Coinbase and Binance Vision alternatives were researched
but their endpoints are also outside the allowed egress; no provider access
or sample-derived observations are claimed. Do not advance Phase 5 as a
substitute for Phase 4B closure under the latest user order. The remaining
measurable gates and external exercise are in the report and existing runbook.

## Advanced Phase 4B verification infrastructure

`phase4b_acceptance.json` records the retained external acceptance requirements;
`scripts/phase4b_acceptance.py --output verification-runs/<new-name>` executes
local full regression and Bandit from a clean checkout, binds the results and
hashes to its actual HEAD, checks browser and restart evidence, rejects missing
contract requirements, and leaves external gates as INDEPENDENT VERIFICATION
REQUIRED. It exits nonzero until all mandatory gates pass. Its local unsigned
manifest can detect accidental corruption only; the owner can fabricate it, so
it cannot certify independent origin or external evidence. A past run does not
certify a later commit. No fixture is accepted as genuine provider evidence.

`scripts/paper_recovery.py` adds a private no-overwrite SQLite online snapshot
and hash-checked restore for the durable paper ledger, validating SQLite and
the paper event hash chain, order view, recovery state and persisted stop.
Local tests exercise reopen, stop persistence, idempotent duplicate order,
incorrect digest, corrupt journal, failure before publication and SIGKILL.
This is not encryption, off-host transfer, independent attestation, rollback
protection, or an atomic recovery point with the separate history archive.
The expected hash must come through an independently protected channel.

The repository is public. The authenticated GitHub App installation reports
`actions:write`, `contents:write`, `workflows:write` despite the separate
repository-administration permission API returning 403. A branch-scoped GitHub
Actions workflow uses standard public-repository GitHub-hosted runners, pinned
action SHAs, lockfile/hash-pinned test dependencies and two isolated jobs. It
runs only local/fixture checks and records logs, not provider requests or an
independently controlled recovery destination. It deliberately returns a
nonzero acceptance result while mandatory gates remain open. It does not
upload billable artifacts; public workflow logs are the limited evidence
channel. GitHub documents standard public-repository runner use as free:
https://docs.github.com/en/billing/concepts/product-billing/github-actions.
Workflow execution and hosted runner availability are NOT claimed until an
actual run has been inspected. Human review, provider identity, trusted time
and independent off-host recovery remain required.

Before this commit the modified worktree passed 248 tests, zero skips, including
a real sandboxed browser and recovery tests. Bandit had nine LOW findings:
the prior six plus three low-risk subprocess-related warnings in the new
verification command. The command does execute fixed local binaries with
argument arrays and no shell; executable search uses the process PATH, which
must be trusted. These are not independently reviewed or suppressed.

GitHub-hosted execution was actually observed for commit
`eed74f38dbae36c48f67bafc2222e56ead1dff3b`: push run
`47645106296` and manually dispatched run `47645116534`. In each, the isolated
fixture-recovery job completed successfully and the local acceptance job
failed with exit 1 (external gates are intentionally nonpassing; the job
summary alone does not establish which internal checks succeeded). GitHub API
job details are accessible, but the complete log download redirected to
`results-receiver.actions.githubusercontent.com`, outside the sandbox allowlist,
and failed with EOF; no complete runner log was obtained locally. Annotations
are now emitted through GitHub's check-run API to expose exact current-commit
local result statuses and evidence hashes without that redirect. This does not
make those unsigned results independently attested.

A separate synthetic-only transfer uses GitHub job outputs to move a compressed
fixture snapshot from one clean runner to a second job, where recovery checks
state digest, journal sequence, restored stop and duplicate-order handling.
This exercises two GitHub-controlled ephemeral runners and is not an
independently controlled encrypted destination, real archive recovery or
reviewer attestation. It must not be classified as Phase 4B off-host acceptance.

Actual GitHub-hosted run `47645369350` evaluated commit
`8bcbf026e609c5d0949671020b7ae519ef6301fa`: the GitHub check annotations
report local full regression PASS and test exit 0, with Bandit exit 1 and
independent verification required. Overall acceptance job failed as designed.
A synthetic-only snapshot was created in one GitHub-hosted job and restored
in another: both annotations reported SHA-256
`b1501568ad38a51eb5b91004453f2c35bdef382ba4a12afcdff27c122b63a28c`,
sequence 6, restored kill switch and unchanged duplicate. The separate
fixture fault-injection job also passed. GitHub-hosted execution is a different
runtime from this sandbox, but GitHub job outputs are not the independently
controlled encrypted destination and isolated reviewed recovery procedure
required by the runbook. This is synthetic fixture evidence only.

At the same commit, the local acceptance run reported 249 tests passed, zero
skips; acceptance returned 1 because independent gates remain unresolved.
A further local Semgrep run of the selected 106 rules reported two ERROR-level
pattern matches in `scripts/phase4b_acceptance.py:30,45` (both subprocess audit
rules, low confidence). The functions use argument vectors and no shell; their
current call sites use fixed commands, while executable lookup depends on the
trusted process PATH. These require independent review; neither match is
suppressed or conclusively adjudicated. Bandit reports nine LOW, including
three subprocess warnings on this tool. Copies of the exact-commit local
report, scans, test log and GitHub API run/annotation metadata are in
`docs/evidence/phase4b-advanced-8bcbf02/`. Complete hosted-run logs could not
be fetched because their download redirects to a host outside allowed egress;
GitHub-side logs may still be available to an authorized browser. Results from
this commit cannot certify any later commit.

After the subprocess audit, the acceptance runner was narrowed further: only
two explicit operations can select fixed argument vectors, and only the two
required Git queries are allowed. A targeted regression rejects unsupported
operations. No shell is used. The subprocess scanner matches may persist and
still need independent adjudication; this defensive change is not claimed to
be an independent assessment.
