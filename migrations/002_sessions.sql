-- migrations/002_sessions.sql — durable owner sessions (section 14).
--
-- Sessions previously lived in process memory only, so every restart or
-- redeploy silently logged the owner out (and failed closed). These rows
-- make owner sessions durable across application restarts while keeping
-- the same single-owner, fail-closed semantics.
--
-- SECURITY: the raw browser session token is a bearer credential. It is
-- NEVER stored here — only the SHA-256 digest of the token (a one-way,
-- non-reversible hash) is persisted, together with the owner email and the
-- expiry timestamp. The raw token exists only in the authenticated browser
-- (and in the server's in-process session object) for the session's life.
-- Anyone with read access to this table cannot reuse a live session, because
-- the digest alone cannot be used to authenticate (the raw token is required
-- to validate) and cannot be reversed to recover the token.
--
-- Scope: session records only. No passwords, hashes or TOTP secrets are
-- stored here. Rows expire (expires_at) and are deleted on logout.
-- Paper-trading safety and live-trading restrictions are unchanged.
--
-- Idempotent: CREATE TABLE/INDEX IF NOT EXISTS.
--
-- Pre-release note (2026-12-27): this migration was never applied to any
-- persistent/external database (only the throwaway local test database created
-- for this PR), so the token column is corrected in place from `token TEXT`
-- to `token_hash TEXT`. No data migration from the old (unreleased) schema is
-- required: no production session rows ever existed.

CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL,
  expires_at DOUBLE PRECISION NOT NULL,
  totp_verified INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS sessions_expires ON sessions(expires_at);
