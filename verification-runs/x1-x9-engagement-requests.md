# X1–X9 External Engagement Requests (Phase B)

**Repository:** jamesrudh-arch/DY-TRADES  
**Branch:** arena/74bfeb06-dy-trades  
**Tested implementation commit:** f241030158eff117c9d438346b1695bf3854aa6d  
**O6 Status:** AUTHORIZED (Phase B external engagement + spending within project scope)  
**Date:** 2026-12-08 (UTC)  
**Status:** Prepared — NOT sent, NO external party contacted

---

## Purpose

Actionable engagement requests for all nine external participants (X1–X9) required for Phase 4B external acceptance. Each request includes: the next actual external dependency, what must be obtained, and who is responsible.

No contracts signed. No legal terms accepted. No restricted repository access disclosed. No appointments fabricated.

---

## X1 — Reviewer Appointer (External Organization)

| Element | Detail |
|---------|--------|
| **Role** | Appoints X2 (independent security reviewer); issues attributable appointment bound to commit f241030 |
| **Next external dependency** | Owner nominates candidate organization; X1 agrees to serve as appointer |
| **Suitable candidates** | OSTIF (contactus@ostif.org, cc helen@ostif.org), OpenSSF, contracted infosec firm |
| **OSTIF contact verified** | derek@ostif.org, contactus@ostif.org, helen@ostif.org (ostif.org/sponsorship/) |
| **OSTIF open call** | Active Dec 2026–Jan 2027, responses by Mar 15 2027 |
| **Required output** | Signed appointment record (verification-runs/reviewer-appointment.json) with Ed25519 signature |
| **Owner action** | Send OSTIF outreach email (verification-runs/ostif-outreach-draft.md) to derek@ostif.org |
| **Blocker** | No email connector available from this agent; owner must send |
| **Status** | NOT ENGAGED |

---

## X2 — Independent Security Reviewer

| Element | Detail |
|---------|--------|
| **Role** | Assesses source code, runtime behavior, scanner outputs (9 Bandit LOW + Semgrep 0); signs security_review attestation bound to f241030 |
| **Next external dependency** | X1 appoints X2; X2 establishes independence |
| **Review package** | verification-runs/x2-security-review-package.md (complete scanner outputs, disposition, qualifications, envelope format) |
| **Required qualifications** | Separate employer, no financial interest, no prior authorship, signed COI disclosure, Ed25519 key with separate custody |
| **Required output** | Signed security_review envelope (dy.external-evidence-envelope@1) bound to f241030 |
| **Blocker** | X1 not yet engaged |
| **Status** | NOT ENGAGED |

---

## X3 — Provider Host Operator

| Element | Detail |
|---------|--------|
| **Role** | Supplies genuine BTCUSDT/XBTUSDT observations over TLS with receipts |
| **Candidates** | Binance (api.binance.com, BTCUSDT /api/v3/klines) or Kraken (api.kraken.com, XBTUSDT /0/public/OHLC) |
| **Genuine data already acquired** | Binance: 140+ hourly BTCUSDT klines, 24hr ticker, exchangeInfo (serverTime 1796708984301ms). Kraken: 140+ hourly XBTUSDT OHLC bars |
| **Files** | verification-runs/evidence-bundle/binance_klines_raw.json, binance_ticker_24hr.json, binance_exchangeInfo.json, kraken_ohlc_raw.json |
| **Next external dependency** | Owner selects provider (O1); contractual access established; outbound HTTPS from deployment environment |
| **Required output** | Provider evidence data JSON + signed envelope (category provider): host, endpoint, instrument, observation_count, bars_received, first_bar, last_bar, receipt_sha256, tls_verified, rights_granted_by, data_freshness_seconds |
| **Owner action** | Complete O1 (provider host selection) based on contractual access knowledge |
| **Blocker** | Sandbox egress restricted (Binance/Kraken TLS EOF from sandbox); deployment environment needed |
| **Status** | NOT AUTHORIZED (sandbox egress restricted) |

---

## X4 — Provider Data-Governance Authority

| Element | Detail |
|---------|--------|
| **Role** | Authorizes research use/retention/redistribution of provider data |
| **Binance contact** | data.license@binance.com (per GitHub issue #521, Dec 7 2026) |
| **Kraken contact** | marketdata@kraken.com (per provider terms analysis) |
| **Binance rights clarification** | Non-commercial educational use permitted under CC BY-NC-SA 4.0 without additional license (GitHub issue #521) |
| **Kraken rights requirement** | Prior authorization required for commercial non-personal use |
| **Next external dependency** | Owner accepts/declines provider terms (O2); X4 issues rights evidence |
| **Required output** | Rights evidence data JSON + signed envelope (category rights): provider, instrument, grantee, scope, authorized_by, valid_from, valid_until |
| **Owner action** | Contact provider data-governance authority; complete O2 (accept/decline) |
| **Blocker** | No email connector available; no provider contacted |
| **Status** | NOT ENGAGED |

---

## X5 — Authenticated Time Service(s)

| Element | Detail |
|---------|--------|
| **Role** | Supplies authenticated UTC (NTS RFC 8915 or RFC 3161 TSA) with offset bounds and freshness |
| **Candidates** | time.cloudflare.com, nts.meta.com, nts.netnod.se, ptbtime1.ptb.de, nts.time.nl |
| **TimeNL NTS info page** | https://nts.time.nl/ reachable — stratum 1 servers ntppool1-4.time.nl, anycast any.time.nl |
| **NTS-KE (TCP 4460)** | Connection reset from sandbox — cannot test |
| **NTP (UDP 123)** | Outside sandbox allowlist — cannot test |
| **Python TLS key exporter** | ssl.SSLContext.export_keying_material unavailable — cannot perform RFC 5705 key derivation |
| **Next external dependency** | Owner selects time source(s) (O3); deployment environment with TCP 4460 + UDP 123 |
| **Required output** | Time evidence data JSON + signed envelope (category time): source_id, type, host, stratum, offset_seconds, authenticated, synced_at |
| **Owner action** | Complete O3 (time source selection); deploy and test NTS from deployment environment |
| **Blocker** | Requires deployment environment outside sandbox |
| **Status** | NOT ENGAGED |

---

## X6 — Independent Storage Controller

| Element | Detail |
|---------|--------|
| **Role** | Administers versioned, encrypted, retention-locked destination for recovery snapshots |
| **Candidates** | AWS S3 Object Lock, IBM Cloud Object Storage Object Lock, Cloudian HyperStore, Wasabi, Backblaze B2 |
| **Next external dependency** | Owner configures trust-policy paths (O4); storage service contract |
| **Required output** | Storage evidence data JSON + signed envelope (category storage): controller, location, encryption, access_boundary, verified_by |
| **Owner action** | Complete O4 approval; provision independent storage |
| **Blocker** | No storage service contracted |
| **Status** | NOT ENGAGED |

---

## X7 — Recovery Key Custodian

| Element | Detail |
|---------|--------|
| **Role** | Holds recovery/decryption keys (threshold/dual-control preferred) |
| **Next external dependency** | X6 storage controller established; key generation and out-of-band distribution |
| **Required output** | Key custody confirmation (part of recovery category evidence) |
| **Blocker** | X6 not yet engaged |
| **Status** | NOT ENGAGED |

---

## X8 — Isolated Recovery Environment Operator

| Element | Detail |
|---------|--------|
| **Role** | Runs restore drills on separate host/network with no shared credentials/trust with production |
| **Next external dependency** | X6 and X7 established; separate infrastructure provisioned |
| **Required output** | Recovery evidence data JSON + signed envelope (category recovery): isolated_host, storage_controller, snapshot_sha256, restore_verified, integrity_check, key_custody_separated, restored_at |
| **Blocker** | X6/X7 not yet engaged |
| **Status** | NOT ENGAGED |

---

## X9 — Independent Restoration Witness

| Element | Detail |
|---------|--------|
| **Role** | Witnesses transfer, isolated restore, integrity/continuity checks; signs restoration record bound to f241030 |
| **Next external dependency** | X8 recovery drill completed; X2 or third-party available as witness |
| **Required output** | Signed restoration record bound to commit f241030 |
| **Blocker** | X8 not yet engaged |
| **Status** | NOT ENGAGED |

---

## Engagement Sequence Summary

| Phase | Step | Action | Dependency |
|-------|------|--------|------------|
| A | A1 | Owner completes O4 approval (trust-policy paths) | Locally decidable |
| A | A2 | Owner completes O5 approval (appointment mechanism) | Locally decidable |
| A | A3 | Owner completes O1 (provider host selection) | Contractual access knowledge |
| A | A4 | Owner completes O2 (data-rights accept/decline) | Provider's actual terms |
| A | A5 | Owner completes O3 (time source selection) | NTS/TSA availability |
| A | A6 | Owner completes O6 (proceed/decline) | Already AUTHORIZED |
| B | B1 | Owner sends OSTIF outreach email | O6 = proceed |
| B | B2 | X1 appoints X2 | B1 |
| B | B3 | X2 establishes independence | B2 |
| B | B4 | X3 provider authorized | A3 |
| B | B5 | X4 authorizes data rights | B4, A4 |
| B | B6 | X5 operates authenticated time | A5 |
| B | B7 | X6 provisions storage | A1/A2 |
| B | B8 | X7 holds keys | B7 |
| B | B9 | X8 prepares isolated host | B7 |
| B | B10 | X9 designated as witness | A6 |

**Immediate next actions (owner):** Complete O4 and O5 approvals (locally decidable, no external info needed), then send OSTIF outreach email.
