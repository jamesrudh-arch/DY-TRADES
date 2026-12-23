-- migrations/001_core.sql — DY-TRADES core schema (section 28 of the master document).
--
-- Idempotent: every statement is CREATE IF NOT EXISTS. Reusing existing tables:
--   - orders        -> existing ledger table created by nexus_ai.store (paper orders)
--   - ledger/events -> existing audit_events table (append-only audit trail)
--   - heartbeat/alerts etc. -> created here (no equivalent in the store yet)
--
-- All timestamps are ISO-8601 UTC strings (same convention as the rest of the app).
-- money/prices are REAL (paper-trading context; no real-money ledger here yet).

CREATE TABLE IF NOT EXISTS _migrations(
  name TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL
);

-- Owner account (DB-backed future path). Primary login today uses Railway
-- variables DY_OWNER_EMAIL / DY_OWNER_PASSWORD_HASH; this table is the
-- durable, DB-migrated form and is reused by later runs, not by current auth.
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT,
  totp_secret TEXT,
  role TEXT DEFAULT 'owner',
  created_at TEXT NOT NULL
);

-- Instrument universe (see section 2 of the master document).
CREATE TABLE IF NOT EXISTS instruments(
  id TEXT PRIMARY KEY,
  symbol TEXT NOT NULL,
  market TEXT NOT NULL,
  provider TEXT,
  tick_size REAL,
  lot_step REAL,
  active INTEGER DEFAULT 1
);

-- Closed bars, stored once and reused (section 4). Unique on instrument+timeframe+time.
CREATE TABLE IF NOT EXISTS bars(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  instrument_id TEXT NOT NULL,
  timeframe TEXT NOT NULL,
  open_time TEXT NOT NULL,
  o REAL NOT NULL,
  h REAL NOT NULL,
  l REAL NOT NULL,
  c REAL NOT NULL,
  v REAL,
  source TEXT NOT NULL,
  UNIQUE(instrument_id, timeframe, open_time)
);
CREATE INDEX IF NOT EXISTS bars_lookup ON bars(instrument_id, timeframe, open_time);

-- Raw quotes with delay flag (section 4).
CREATE TABLE IF NOT EXISTS quotes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  instrument_id TEXT NOT NULL,
  bid REAL NOT NULL,
  ask REAL NOT NULL,
  last REAL,
  received_at TEXT NOT NULL,
  delayed INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS quotes_received ON quotes(instrument_id, received_at);

-- Strategy registry (section 6).
CREATE TABLE IF NOT EXISTS strategies(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL,
  version TEXT NOT NULL,
  params TEXT,            -- JSON
  status TEXT DEFAULT 'draft'
);

-- Walk-forward backtest reports (section 11, 33).
CREATE TABLE IF NOT EXISTS backtests(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  strategy_id INTEGER NOT NULL,
  range TEXT,
  costs TEXT,             -- JSON
  trials INTEGER DEFAULT 0,
  metrics TEXT            -- JSON
);

-- Trade/decision cases (section 5). Unique on signal_key — one case per signal.
CREATE TABLE IF NOT EXISTS cases(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  signal_key TEXT NOT NULL UNIQUE,
  instrument_id TEXT NOT NULL,
  strategy_id INTEGER,
  regime TEXT,
  snapshot TEXT,          -- JSON
  score REAL,
  state TEXT NOT NULL DEFAULT 'open',
  verdict TEXT
);
CREATE INDEX IF NOT EXISTS cases_signal ON cases(signal_key);

-- Per-gate outcomes for a case (section 5).
CREATE TABLE IF NOT EXISTS gate_results(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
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
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id INTEGER NOT NULL,
  summary TEXT,
  links TEXT,             -- JSON
  severity TEXT,
  verdict TEXT,
  prompt_version TEXT,
  raw_reply TEXT
);
CREATE INDEX IF NOT EXISTS research_case ON research(case_id);

-- Fills (section 8). Orders live in the existing store.orders ledger.
CREATE TABLE IF NOT EXISTS fills(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id TEXT NOT NULL,
  qty REAL NOT NULL,
  price REAL NOT NULL,
  fee REAL,
  slippage REAL,
  at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS fills_order ON fills(order_id);

-- Open positions (section 8).
CREATE TABLE IF NOT EXISTS positions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  instrument_id TEXT NOT NULL,
  qty REAL NOT NULL,
  average_price REAL,
  stop REAL,
  target REAL,
  opened_at TEXT NOT NULL
);

-- Lessons learned (section 9).
CREATE TABLE IF NOT EXISTS lessons(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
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
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  kind TEXT NOT NULL,
  message TEXT NOT NULL,
  acknowledged INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS alerts_at ON alerts(at);

-- Worker health.
CREATE TABLE IF NOT EXISTS heartbeats(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  worker TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS heartbeats_worker ON heartbeats(worker, ts);
