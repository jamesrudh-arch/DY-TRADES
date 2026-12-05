"""Backup the NEXUS ledger DB + export audit trail as JSON.

Usage: python3 scripts/backup.py [db_path] [out_dir]
Defaults: db = $NEXUS_DB or nexus_paper.db ; out = backups/<timestamp>/
"""
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    import os
    db = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("NEXUS_DB", "nexus_paper.db"))
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "backups") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    if db.exists() and str(db) != ":memory:":
        shutil.copy2(db, out / db.name)
        print(f"copied {db} -> {out / db.name}")
    else:
        print(f"no DB file at {db} (in-memory mode) — exporting empty audit")
    from nexus_ai.store import Store
    store = Store(str(db) if db.exists() else ":memory:")
    audit = {"exported_at_utc": datetime.now(timezone.utc).isoformat(),
             "counts": store.counts(), "audit": store.recent_audit(10000),
             "decisions": store.recent_decisions(10000)}
    (out / "audit_export.json").write_text(json.dumps(audit, indent=2, default=str))
    store.close()
    print(f"wrote {out / 'audit_export.json'}")


if __name__ == "__main__":
    main()
