# iPhone handoff — superseded security guidance

The older public-preview and MT4/MT5 live-setup instructions have been removed:
Phase 4B is paper-only; live connection, authorization, orders and promotion
are disabled. No broker credentials should be entered.

The server binds loopback only. Protected endpoints require separate reader and
operator token files, and staging has a narrow allowlist which does not serve the
dashboard. The development dashboard accepts a local token in page memory;
its reader/operator selector does not grant authorization. It is not ready for
remote iPhone use without a separately reviewed private authenticated gateway,
TLS, individual access controls and appropriate content security review. Do
not forward the server publicly merely to use the phone. The backend worker is
independent of the mobile browser; closing the phone must not run or stop it.

See `23_phase4b_staging_verification.md` and the latest remediation report for
current setup, tests, security limitations and external-connectivity status.
