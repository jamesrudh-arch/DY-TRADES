# Archive-first prediction integration — progress

This is a Phase 4B increment, not Phase 4B completion. Audit and staged plan:
`18_phase4b_prediction_integration_audit.md`.

## Archive research cycle

`archive_cycle` reads an explicitly selected source's point-in-time hourly
BTC/ETH spot observations from the persistent archive, validates exact
continuity, freshness and classification, then runs the existing research and
adversarial verification pipeline. Forecasts store the complete immutable
observation-ID information set, creation time and cutoff, horizon, entry
reference, side-relative uncalibrated probability, strategy/model, regime,
uncertainty, evidence and contradictory findings. Prediction identity is stable
per entry/strategy/model/horizon; repeat cycles return the original forecast,
never rewrite it. If the data are unavailable, incomplete, stale or not
supported, the cycle returns NO_TRADE/INSUFFICIENT_EVIDENCE. A price-derived
quote is marked non-executable, always vetoes qualification, and no paper or
live order is placed by this archive research path.

Only the 24/7 spot calendar is supported; no assumption is made about exchange
holidays, halts or other assets. Provider-labelled historical bars are still
unverified, and synthetic rows remain labelled synthetic. Source identity and
receipt timestamps depend on trusted local acquisition; hashes are not proof of
provider identity. Legacy in-memory cycles and legacy predictions remain
separate and unchanged. HTTP/API and performance integration follows.

Four synthetic tests verify creation, cutoff, outcome ID linkage, missing data,
repeat execution and restart. Full regression: **150 passed**. No external
provider connectivity or predictive skill is claimed.
