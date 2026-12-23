# Phase 4B Authenticated Time Source Comparison (O3)

**Branch:** `arena/74bfeb06-dy-trades`
**HEAD:** `3bbb213b69f8b586079d03efa3f0b70593d3da21`
**Date:** 2026-12-07 (UTC)
**Status:** Reference information for owner decision O3. No time source is selected by this document.

---

## Purpose

Compare authenticated time source candidates for the `trusted_time` acceptance gate. The owner must select one or more authenticated time sources. This document provides technical comparison data only.

---

## What Trusted Time Is (and Is Not)

**Trusted time** is authenticated UTC from independently operated sources (NTS RFC 8915 or RFC 3161 TSA), with:
- Source identity and authentication records
- Stratum and offset bounds
- Freshness and sync timestamps
- Multiple sources for disagreement detection

**Trusted time is NOT:**
- Local wall clock
- Sandbox clock
- HTTPS `Date` header
- System `date` output
- Any self-attested time

---

## Candidate Time Sources

### NTS (RFC 8915) — Authenticated NTP

| Source | Host | Location | Stratum | NTS-KE (TCP 4460) | NTP (UDP 123) | Notes |
|--------|------|----------|---------|-------------------|---------------|-------|
| Cloudflare | `time.cloudflare.com` | Anycast | Not specified | Yes | Yes | Free public |
| Meta | `nts.meta.com` | Global | Not specified | Yes | Yes | Free public |
| Netnod | `nts.netnod.se` | Sweden | Stratum 1 | Yes | Yes | Free public |
| PTB | `ptbtime1.ptb.de` | Germany | Stratum 1 | Yes | Yes | Free public |
| SIDN | `nts.time.nl` | Netherlands | Stratum 1 | Yes | Yes | Free public |

### RFC 3161 TSA — Timestamp Authority

| Source | Host | Notes |
|--------|------|-------|
| (various) | provider-specific | Not contacted or trusted by this project. Must be independently evaluated. |

---

## Technical Requirements

| Requirement | Description |
|-------------|-------------|
| Authentication | NTS-KE (TCP 4460) + authenticated NTP (UDP 123), or RFC 3161 TSA |
| Trust anchor | Ed25519 key or TSA certificate pinned in trust policy |
| Offset bound | `abs(offset_seconds) <= max_offset_seconds` from policy |
| Multiple sources | Recommended for disagreement detection |
| Freshness | `synced_at` timestamp must be recent |
| Sandbox access | NTS-KE and NTP destinations are outside the sandbox outbound allowlist |

---

## Risks

- If no authenticated time source is engaged, `trusted_time` cannot pass.
- A single time source creates a single point of failure and no disagreement detection.
- Clock accuracy and synchronization must be independently examined.
- Network access to time services must be available from the deployment environment.

---

## Recommended Choice

Select multiple authenticated time sources (e.g., two or more NTS servers) to enable disagreement detection. Confirm each source's identity, stratum, synchronization records, offset bounds, and freshness before trusting.

**Recommendation is not a decision.**

### What happens after the decision

- O3 selection is recorded.
- Time source identity and trust anchor must be pinned in the trust policy (O4).
- Enables X5 engagement (authenticated time service operator).
