-- migrations/002_sessions.sql — durable owner sessions (section 14).
--
-- Sessions previously lived in process memory only, so every restart or
-- redeploy silently logged the owner out (and failed closed). These rows
-- make owner sessions durable across application restarts while keeping
-- the same single-owner, fail-closed semantics.
--
-- Scope: session records only. No passwords, hashes or TOTP secrets are
-- stored here — only the random 32-byte session token, the owner email and
-- the expiry timestamp. Rows expire (expires_at) and are deleted on logout.
-- Paper-trading safety and live-trading restrictions are unchanged.
--
-- Idempotent: CREATE TABLE/INDEX IF NOT EXISTS.

CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL,
  expires_at DOUBLE PRECISION NOT NULL,
  totp_verified INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sessions_expires ON sessions(expires_at);
