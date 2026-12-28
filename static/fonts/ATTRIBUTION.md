# Bundled fonts — Geist / Geist Mono

Self-hosted, no external CDN dependency. Fonts are served from `/fonts/` by
`nexus_ai` and allowlisted by `_is_font_path()` in `nexus_ai/server.py`
(the CSP `font-src 'self'` only permits these local paths — no Google Fonts).

- **Geist** — 400 / 500 / 600 / 700 (latin) — `geist-400.woff2` … `geist-700.woff2`
- **Geist Mono** — 400 / 500 / 600 (latin) — `geist-mono-400.woff2` … `geist-mono-600.woff2`

Both families are licensed under the **SIL Open Font License, Version 1.1**
(full text in `OFL.txt` in this directory).

## Copyright & attribution

- **Geist** and **Geist Mono**: Copyright 2024 The Geist Project Authors
  (https://github.com/vercel/geist-font)
- Distribution package (exact bytes verified, see hashes below):
  - `@fontsource/geist@6.0.1` — latin-normal subsets
  - `@fontsource/geist-mono@6.0.1` — latin-normal subsets

## Integrity (SHA-256 of the bundled files)

| File | SHA-256 |
|---|---|
| `geist-400.woff2` | `cec4af5561dde70e32dae9ad8fd249ff4ded7db16518f5485985140bb7497570` |
| `geist-500.woff2` | `a5f943a9d156360f2a7f61eff43e1e0712ca4b34f0182d1addc1d6a084fe7bcf` |
| `geist-600.woff2` | `a4ad0031aa6d5576a119b3b9f51df2dae94daa350730a798a8ada5efdd2bccde` |
| `geist-700.woff2` | `0f5e4758328db2591e843b180464d4e5914706ff01616a7b1695ae5f3bef598b` |
| `geist-mono-400.woff2` | `aa83c658c0ba4d1c3507d0201c7d554c5a45ebd14be77c47ca303eea439542d0` |
| `geist-mono-500.woff2` | `d8c40eed21e945a109b201e886292fa4b49a95fdc042f6135d42f788c7d979b6` |
| `geist-mono-600.woff2` | `0d0ed998783001b730b9af9de29ef56ab4b63b8ee3c1e6188507be31e4e06c65` |

The bundled woff2 files are byte-identical to the latin-normal subsets of the
npm packages above (verified against the fetched tarballs).

## Licence terms (summary)

SIL OFL 1.1: fonts may be used, studied, modified and redistributed freely as
long as they are not sold by themselves; derivative works may not use a Reserved
Font Name. The bundled files are unmodified from the distribution packages.
See `OFL.txt` for the full text.
