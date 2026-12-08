# Phase 4B scanner findings disposition

**Commit:** `29af9506eef9efd5d7e6bfb7808986e8fd8d2fff` (working tree also carries the uncommitted
process-boundary and external-evidence changes described in this session).
**Scanner runs:** fresh, independent, reproduced from clean checkouts:
- Bandit 1.9.4 via `.venv/bin/python -I -m bandit -r nexus_ai scripts -f json` → 9 findings, all
  `LOW`, 0 errors, exit 1 (`/tmp/dy-scanner-lockdown/bandit-current.json`).
- Semgrep 1.141.0 via `.venv/semgrep/bin/python -I -c ...` with pinned rules digest
  `54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3` → 2 findings, 0 errors,
  exit 1 (`/tmp/dy-scanner-lockdown/semgrep-current.json`).

**No finding is suppressed, excluded, downgraded, or silenced.** There are no `nosec` comments and no
scanner exclusions. Remaining findings require independent technical disposition; the engineering
assessment below is documentation for that disposition, not independent review itself.

## Bandit findings

| # | Tool | ID | Location | Finding | Engineering disposition |
|---|------|----|----------|---------|-------------------------|
| 1 | Bandit | B311 | `nexus_ai/market_data.py:145` | `random.Random` seeded from SHA-256 for `ReplayFeed.bars` | Non-cryptographic synthetic replay fixture. Output is deterministic by design and pinned by `test_deterministic_replay_and_bootstrap_baseline`. Not used for keys, nonces, signatures, or market decisions. No secret material on this path. Kept, unsuppressed. |
| 2 | Bandit | B311 | `nexus_ai/stat_validation.py:116` | `random.Random` for circular-block bootstrap | Statistical bootstrap resampling, not authentication or secret generation. Predictability is a documented limitation of the interval method, not a vulnerability. Kept, unsuppressed. |
| 3 | Bandit | B105 | `nexus_ai/portfolio.py:358` | `"pass": False` flagged as possible hardcoded password | Boolean gate result key, not a credential. The string `"False"` is a JSON gate field consumed by the orchestrator; Bandit's heuristic cannot distinguish it from a password. Kept, unsuppressed; independent review of business semantics requested. |
| 4 | Bandit | B105 | `nexus_ai/portfolio.py:366` | `"pass": False` flagged as possible hardcoded password | Same as #3 (overflow-error branch). |
| 5 | Bandit | B105 | `nexus_ai/verification.py:124` | `"pass": False` flagged as possible hardcoded password | Boolean gate result for missing/malformed portfolio context; changed from `True` to `False` precisely so an unassessed portfolio cannot qualify. Kept, unsuppressed. |
| 6 | Bandit | B105 | `nexus_ai/verification.py:133` | `"pass": None` flagged as possible hardcoded password | `None` denotes a pending risk gate, not a positive verdict; the engine paper-order path calls `risk.evaluate` separately and places no order without approval. Kept, unsuppressed. |
| 7 | Bandit | B404 | `scripts/phase4b_acceptance.py:14` | `import subprocess` | The acceptance evaluator is a subprocess orchestrator for Git, Bandit, Semgrep, and the unittest runner. Importing `subprocess` is intrinsic to that role. The calls use fixed argv lists, `shell=False` (never set), allowlisted child environments, and fixed resolved interpreters. Kept, unsuppressed. |
| 8 | Bandit | B603 | `scripts/phase4b_acceptance.py:62` | `subprocess.check_output` (Git) | Fixed `/usr/bin/git` (identity-validated: regular, executable, root-owned, not a symlink; never resolved via PATH or `GIT_*`), fixed argv, stripped child environment, `stderr=DEVNULL`, caller-controlled arguments limited to a whitelisted operation set in `git()`. Kept, unsuppressed. |
| 9 | Bandit | B603 | `scripts/phase4b_acceptance.py:163` | `subprocess.run` (test runner / scanner children) | Fixed interpreter (`CHECK_PYTHON` / `SEMGREP_PYTHON`), isolated `-I` mode for Bandit and Semgrep, allowlisted environment, output path as a single argument, no shell. Kept, unsuppressed. |

## Semgrep findings

| # | Tool | ID | Location | Finding | Engineering disposition |
|---|------|----|----------|---------|-------------------------|
| 1 | Semgrep | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:62` | `check_output` without a static string | Same orchestration call as Bandit #8. The command list is constructed from trusted constants plus whitelisted Git arguments; no external or caller-controlled data reaches it through this path. Kept, unsuppressed. |
| 2 | Semgrep | dangerous-subprocess-use-audit | `scripts/phase4b_acceptance.py:163` | `run` without a static string | Same orchestration call as Bandit #9. Executable, arguments, environment, working directory, timeout, and streams are all fixed or allowlisted. Kept, unsuppressed. |

## Scope boundary

These scans cover the local acceptance automation only. They do not authenticate the parent
interpreter, the mutable checkout, the operating system, the compiler, or the browser; they do not
cover executable provenance or TOCTOU replacement of the toolchain (see the process-boundary notes
in this session). Independent security review must adjudicate the residual risk of findings #7-9 and
#1-2 under the deployment threat model.

## Reproduction

```
.venv/bin/python -I -m bandit -r nexus_ai scripts -f json -o bandit.json -q      # exit 1, 9 LOW
.venv/semgrep/bin/python -I -c 'from semgrep.console_scripts.entrypoint import main; main()' \
  scan --error --metrics=off --disable-version-check \
  --config $RULES/python/lang/security --config $RULES/python/requests/security \
  --config $RULES/javascript/browser/security --json --output semgrep.json nexus_ai scripts static
```
where `$RULES` is the pinned semgrep-rules checkout at
`8eb1ac1eaf0926a8b0434a68552f74edcda40db4` with digest
`54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3`.
