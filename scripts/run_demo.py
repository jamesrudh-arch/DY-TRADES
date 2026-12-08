"""Run one full vertical-slice cycle for every instrument and print a report.

Usage: python3 scripts/run_demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nexus_ai.engine import NexusEngine


def main():
    eng = NexusEngine(seed=7)
    print("NEXUS-AI demo — feed: SYNTHETIC_REPLAY (not live market data)")
    for r in eng.run_all_cycles():
        d = r.get("decision") or {}
        o = r.get("paper_order") or {}
        print(f"- {r['instrument_id']}: {r['state']} reasons={d.get('reasons')} "
              f"paper_order={o.get('state')} filled={o.get('filled_qty')}")
    bt = eng.run_backtest("EURUSD.SPOT")
    print(f"Backtest EURUSD (synthetic): trades={bt['n_trades']} "
          f"net={bt['pnl_summary_net_of_costs']['net_pnl']} "
          f"win_rate={bt['pnl_summary_net_of_costs']['win_rate']}")
    print("Ledger:", eng.store.counts())
    print("Live option:", eng.live.state_dict()["next_step"])
    print("Run the server for the iPhone dashboard: python3 -m nexus_ai.server")


if __name__ == "__main__":
    main()
