-- migrations/001_core.sql — DY-TRADES core schema (section 28 of the master document).
-- Target: Supabase Postgres (applied via nexus_ai.migrations / psycopg).
--
-- Idempotent: every statement is CREATE IF NOT EXISTS / CREATE UNIQUE INDEX IF NOT EXISTS.
-- Timestamps are ISO-8601 UTC strings (same convention as the rest of the app).
-- Money/prices are DOUBLE PRECISION (paper-trading context).
--
-- Tables here cover:
--   * Core schema (section 28): users, instruments, bars, quotes, strategies,
--     backtests, cases, gate_results, research, fills, positions, lessons,
--     settings, alerts, heartbeats.
--   * Runtime ledger tables (replacing the SQLite ledger that used to live in
--     the ledger file — these are replayed from the SQLite outbox):
--     audit_events, candidates, decisions, orders, predictions, experiments,
--     regimes, incidents, portfolio_snapshots, observations, paper_events.

-- ---------------------------------------------------------------------------
-- Core schema (section 28)
-- ---------------------------------------------------------------------------

-- Owner account (DB-backed durable path; current login still uses Railway
-- variables DY_OWNER_EMAIL / DY_OWNER_PASSWORD_HASH).
CREATE TABLE IF NOT EXISTS users(
  id SERIAL PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT,
  totp_secret TEXT,
  role TEXT DEFAULT 'owner',
  created_at TEXT NOT NULL
);

-- Instrument universe (section 2).
CREATE TABLE IF NOT EXISTS instruments(
  id TEXT PRIMARY KEY,
  symbol TEXT NOT NULL,
  market TEXT NOT NULL,
  provider TEXT,
  tick_size DOUBLE PRECISION,
  lot_step DOUBLE PRECISION,
  active INTEGER DEFAULT 1
);

-- Closed bars, stored once and reused (section 4). Unique on instrument/timeframe/time.
CREATE TABLE IF NOT EXISTS bars(
  id SERIAL PRIMARY KEY,
  instrument_id TEXT NOT NULL,
  timeframe TEXT NOT NULL,
  open_time TEXT NOT NULL,
  o DOUBLE PRECISION NOT NULL,
  h DOUBLE PRECISION NOT NULL,
  l DOUBLE PRECISION NOT NULL,
  c DOUBLE PRECISION NOT NULL,
  v DOUBLE PRECISION,
  source TEXT NOT NULL,
  UNIQUE(instrument_id, timeframe, open_time)
);
CREATE INDEX IF NOT EXISTS bars_lookup ON bars(instrument_id, timeframe, open_time);

-- Raw quotes with delay flag (section 4).
CREATE TABLE IF NOT EXISTS quotes(
  id SERIAL PRIMARY KEY,
  instrument_id TEXT NOT NULL,
  bid DOUBLE PRECISION NOT NULL,
  ask DOUBLE PRECISION NOT NULL,
  last DOUBLE PRECISION,
  received_at TEXT NOT NULL,
  delayed INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS quotes_received ON quotes(instrument_id, received_at);

-- Strategy registry (section 6).
CREATE TABLE IF NOT EXISTS strategies(
  id SERIAL PRIMARY KEY,
  code TEXT NOT NULL,
  version TEXT NOT NULL,
  params TEXT,            -- JSON
  status TEXT DEFAULT 'draft'
);

-- Walk-forward backtest reports (section 11, 33).
CREATE TABLE IF NOT EXISTS backtests(
  id SERIAL PRIMARY KEY,
  strategy_id INTEGER NOT NULL,
  range TEXT,
  costs TEXT,             -- JSON
  trials INTEGER DEFAULT 0,
  metrics TEXT            -- JSON
);

-- Trade/decision cases (section 5). Unique on signal_key — one case per signal.
CREATE TABLE IF NOT EXISTS cases(
  id SERIAL PRIMARY KEY,
  signal_key TEXT NOT NULL UNIQUE,
  instrument_id TEXT NOT NULL,
  strategy_id INTEGER,
  regime TEXT,
  snapshot TEXT,          -- JSON
  score DOUBLE PRECISION,
  state TEXT NOT NULL DEFAULT 'open',
  verdict TEXT
);
CREATE INDEX IF NOT EXISTS cases_signal ON cases(signal_key);

-- Per-gate outcomes for a case (section 5).
CREATE TABLE IF NOT EXISTS gate_results(
  id SERIAL PRIMARY KEY,
  case_id INTEGER NOT NULL,
  gate TEXT NOT NULL,
  passed INTEGER NOT NULL,
  reason TEXT,
  measured TEXT,
  "limit" TEXT,
  at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS gate_results_case ON gate_results(case_id);

-- Research notes per case (section 19).
CREATE TABLE IF NOT EXISTS research(
  id SERIAL PRIMARY KEY,
  case_id INTEGER NOT NULL,
  summary TEXT,
  links TEXT,             -- JSON
  severity TEXT,
  verdict TEXT,
  prompt_version TEXT,
  raw_reply TEXT
);
CREATE INDEX IF NOT EXISTS research_case ON research(case_id);

-- Fills (section 8). Orders live in the ledger.orders table below.
CREATE TABLE IF NOT EXISTS fills(
  id SERIAL PRIMARY KEY,
  order_id TEXT NOT NULL,
  qty DOUBLE PRECISION NOT NULL,
  price DOUBLE PRECISION NOT NULL,
  fee DOUBLE PRECISION,
  slippage DOUBLE PRECISION,
  at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS fills_order ON fills(order_id);

-- Open positions (section 8).
CREATE TABLE IF NOT EXISTS positions(
  id SERIAL PRIMARY KEY,
  instrument_id TEXT NOT NULL,
  qty DOUBLE PRECISION NOT NULL,
  average_price DOUBLE PRECISION,
  stop DOUBLE PRECISION,
  target DOUBLE PRECISION,
  opened_at TEXT NOT NULL
);

-- Lessons learned (section 9).
CREATE TABLE IF NOT EXISTS lessons(
  id SERIAL PRIMARY KEY,
  text TEXT NOT NULL,
  supporting_cases TEXT,  -- JSON
  approved_by TEXT,
  status TEXT DEFAULT 'candidate'
);

-- Configuration (section 14).
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,
  value TEXT,
  updated_at TEXT NOT NULL
);

-- Notices and alerts (section 14).
CREATE TABLE IF NOT EXISTS alerts(
  id SERIAL PRIMARY KEY,
  at TEXT NOT NULL,
  kind TEXT NOT NULL,
  message TEXT NOT NULL,
  acknowledged INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS alerts_at ON alerts(at);

-- Worker health.
CREATE TABLE IF NOT EXISTS heartbeats(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  worker TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS heartbeats_worker ON heartbeats(worker, ts);

-- ---------------------------------------------------------------------------
-- Runtime ledger tables (replayed from the SQLite outbox)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS audit_events(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL,
  payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_events_kind ON audit_events(kind, ts);

CREATE TABLE IF NOT EXISTS candidates(
  candidate_id TEXT PRIMARY KEY,
  ts TEXT NOT NULL,
  instrument_id TEXT,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  candidate_id TEXT,
  state TEXT,
  payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS decisions_candidate ON decisions(candidate_id);

CREATE TABLE IF NOT EXISTS orders(
  client_order_id TEXT PRIMARY KEY,
  ts TEXT NOT NULL,
  account_id TEXT,
  instrument_id TEXT,
  state TEXT,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS predictions(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  candidate_id TEXT,
  payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS predictions_candidate ON predictions(candidate_id);

CREATE TABLE IF NOT EXISTS experiments(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  name TEXT,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regimes(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  instrument_id TEXT,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incidents(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  kind TEXT,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS portfolio_snapshots(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observations(
  id SERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  instrument_id TEXT,
  source TEXT,
  label TEXT,
  payload TEXT NOT NULL
);

-- Append-only, hash-chained paper event journal (one row per paper event;
-- the hash chain is verified on replay).
CREATE TABLE IF NOT EXISTS paper_events(
  seq INTEGER PRIMARY KEY,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL,
  detail TEXT NOT NULL,
  snapshot TEXT NOT NULL,
  previous_hash TEXT NOT NULL,
  event_hash TEXT NOT NULL
);
