# Runtime dependencies & licences (current)

This is the current (as of 2026-12) dependency and licence record for the
runtime and the test-only toolchain. Historical Phase-2/3/4 licence reports
remain in the Phase-2/3 verification docs and are NOT altered by this file.

## Runtime (production path — `requirements.txt`)

| Dependency | Version | Licence | Used for |
|---|---|---|---|
| Python 3.11 stdlib | — | PSF/BSD | All application logic |
| `cryptography` | 51.0.1 (root, pinned, hash-locked) | Apache-2.0 OR BSD-3-Clause | AES-256-GCM recovery, PBKDF2 password hashing |
| `psycopg[binary]` | 3.2.12 (root, pinned, hash-locked) | LGPL-3.0-only | Supabase Postgres driver (durable ledger) |
| `cffi` / `pycparser` | 2.1.1 / 3.12 (transitive, hash-locked) | BSD-3-Clause / MIT | cryptography runtime deps |

Note (2026-12-31): root `requirements.txt` was aligned with CI
(`tests/ci/requirements.txt`) — both pin `cryptography==51.0.1` with the same
hash. The root file is now fully hash-locked (cryptography, psycopg,
psycopg-binary, typing_extensions, cffi, pycparser), verified with a clean
hash-locked install and app import against cryptography 51.0.1. Neither
liceuse forbids this use. See EXECUTION_LOG.md 2026-12-31 for install/test
verification and the known-vulnerability audit (pip-audit).

## Bundled fonts (self-hosted, no CDN)

`static/fonts/` — Geist and Geist Mono, latin subsets only (400–700 Geist;
400–600 Geist Mono).

- Licence: **SIL Open Font License, Version 1.1** — full text in
  `static/fonts/OFL.txt`; copyright + SHA-256 attribution in
  `static/fonts/ATTRIBUTION.md`.
- Source packages (exact bytes verified): `@fontsource/geist@6.0.1` and
  `@fontsource/geist-mono@6.0.1` (Latin subsets, unmodified).
- Copyright 2024 The Geist Project Authors (https://github.com/vercel/geist-font)
- CSP is `font-src 'self'` and the font path is allowlisted at
  `_is_font_path()` (`nexus_ai/server.py`) — unknown paths are rejected.
  No Google Fonts or external font hosts are used anywhere.

## Test & security toolchain (`tests/ci/requirements.txt` + `tests/ci/package-lock.json`)

All pinned and hash-locked (`pip install --require-hashes`). Linux x86-64 /
Python 3.11 / Node 22.

| Dependency | Version | Licence | Used for |
|---|---|---|---|
| `bandit` | 1.9.4 | Apache-2.0 | SAST on nexus_ai + scripts |
| `embedded-postgres` | 18.6.3 | Apache-2.0 | Real ephemeral PostgreSQL in real-PG tests |
| `psycopg[binary]` | 3.2.12 | LGPL-3.0-only | PostgreSQL driver in tests |
| `playwright-core` | 1.57.0 | Apache-2.0 | Real-browser gate (`tests/ci/node_modules`) |
| `jsdom` | 31.3.0 | MIT | DOM security checks |
| `jsdom` transitive closure | see `package-lock.json` | BSD-3/Apache-2.0/MIT | `npm audit --audit-level=low` clean |
| `@sparticuz/chromium` wrapper | 158.0.1 | MIT | Provisions the pinned Chromium binary (@sparticuz/chromium) |
| Chromium (binary) | 158.0.8127.0 | BSD-3-Clause | Sandboxed headless gate — `scripts/provision_browser.sh` |
| `semgrep` | 1.141.0 | LGPL-2.1-or-later | SAST policy rules (pinned ref + digest) |
| `fasteners` / `platformdirs` / `psutil` | 0.19 / 4.3.6 / 7.0.0 | MIT | embedded-postgres runtime deps |

Integrity pins:

- `tests/ci/requirements.txt` — pip hash pins for Python packages.
- `tests/ci/package-lock.json` — npm lock for browser test tooling.
- `scripts/provision_browser.sh` — `@sparticuz/chromium@158.0.1` + byte-count
  (221207776 bytes) + version gate (Chromium 158.0.8127.0).
- `tests/ci/semgrep-requirements.txt` — hash pins for semgrep and its deps.

No third-party copyleft code is vendored into the runtime path; the only
LGPL component is `psycopg`, used as an external dependency and never
modified or linked into a combined work in this repository.
