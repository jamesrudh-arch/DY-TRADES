# ADR-001 — Trading engine: slice now on stdlib Python, spike NautilusTrader in Phase 2

Status: accepted (Milestone 1) · Date: 2026-12-05

## Context
Blueprint asks to compare NautilusTrader vs QuantConnect LEAN before committing.
This environment: Python 3.11.2, Linux, no MT4/MT5 terminal, outbound network
restricted (no exchange APIs). NautilusTrader 2.x wheels require Python ≥3.13.
LEAN local CLI needs Docker/.NET-class tooling and paid-tier data access.

## Decision
1. Milestone 1 implements the blueprint's contracts (instrument master, data
   validation, research packet/challenge, decision gates, risk gate, paper
   engine, ledgers, MT4/MT5 adapters, PWA) in dependency-free Python.
2. Phase 2 runs a time-boxed spike: same strategy on NautilusTrader (Python
   3.13+ host) vs LEAN, scored on the blueprint's proof-of-fit list
   (instruments, replay, paper, fills/fees/funding, rolls, options, adapters,
   persistence/recovery, Python integration, ops complexity).
3. Pick ONE primary engine from spike evidence; keep the slice's risk/paper/
   ledger contracts as the acceptance harness.

## Consequences
+ Working, tested vertical slice today; no fake engine claims.
− No nanosecond replay or venue matching yet; paper fills are modelled, disclosed.
− MT5 live connect needs a Windows host with the terminal (by design, reported honestly).
