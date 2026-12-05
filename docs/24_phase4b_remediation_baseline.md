# Increment 4 remediation — baseline audit

2026-12-05, branch `arena/74bfeb06-dy-trades`, clean working tree, HEAD
`6252e781985b405a9558897efc2b8252567357c7`. Repository origin is the requested
GitHub repository. Reviewed docs 14 and 21–23, server startup/Handler, staging
roles, providers, acquisition receipts, archive/resolver, backup and restore.
`python3 -m unittest discover -s tests`: 184 passed; inherited HTTP socket
ResourceWarnings. Bandit 1.9.4 on `nexus_ai scripts`: exit 1, 12 findings
(1 high, 4 medium, 7 low), enumerated in the final report.

Staging is loopback-only with token files and narrow endpoints, but development
is the default, binds all interfaces and accepts unauthenticated POSTs when no
token is configured. Importing Handler and starting a custom server also uses
the development authorization path. The staging API never implemented true
individual identity, TLS, external audit or hosted deployment. No genuine
market data or independent recovery was verified.

The high Bandit result is MD5 used as a deterministic simulation seed, not
unsafe deserialization; seed collisions and MD5 are inappropriate as a digest,
and simulation trajectories change if the algorithm changes. Replay generates
prices in memory; `CsvBarFeed` explicitly opens a caller-specified local file.
Source inspection found no pickle/marshal deserialization, shell command,
`eval` or `exec` in the replay feed. CSV path is not exposed through HTTP but
must remain a trusted local operator input, not a sandboxed file service.
Legacy `urllib_fetcher` can open arbitrary schemes/hosts and follow redirects;
quote failover catches errors silently and unconditionally falls back to replay
regardless of the fallback flag. Bandit also reports parameterized SQL assembled
from question marks/fixed table names, deterministic simulation PRNGs and
verification dictionaries whose boolean key `pass` resembles a password.
Treat these findings individually; do not suppress them or mislabel false
positives as exploitable vulnerabilities.

Archive reports classify synthetic and unverified historical sources separately;
no independently verified market-data research path/attestation exists. Raw
linkage is present for new Binance/Kraken capture, not all historical rows.
The snapshot utility verifies a local copy but no separate destination,
interrupted restore or off-host disaster recovery has been demonstrated.
