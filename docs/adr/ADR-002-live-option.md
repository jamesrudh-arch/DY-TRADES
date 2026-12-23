# ADR-002 — Live trading as a connectable option (MT4/MT5)

Status: accepted · Date: 2026-12-05 · Decided by user

## Decision
Live trading is available as an option when a platform is connected:
connect (MT5 official API or MT4 bridge EA) → test connection → authorise a
mandate (capital, max daily loss, instruments, explicit confirmation) → arm.
Before that, live orders cannot route; internal paper trading works with no
connection. A paper-validation pass alone never arms live. Disarm/disconnect
are one tap away; the emergency stop blocks new orders in both modes.

## Rationale
User operates MT4/MT5-class platforms and wants live ready to enable on
connection, without hard-disabling it. The connect+authorise gate preserves
the blueprint's safety intent (no accidental/funded routing, deterministic
risk limits from the mandate, reconciliation of unknown outcomes) while
making live a first-class, visible option in the control centre.
