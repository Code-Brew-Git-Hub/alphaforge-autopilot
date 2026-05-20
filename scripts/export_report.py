from __future__ import annotations
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from pathlib import Path

from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.memory.storage import build_storage

if __name__ == "__main__":
    configs = ConfigLoader().load_all()
    storage = build_storage(resolve_data_dir(configs))
    report = storage.reports_dir / "basic_report.md"
    status = storage.latest_agent_status()
    portfolio = storage.fetch_latest_payload("portfolio_snapshots")
    report.write_text(f"# AlphaForge Basic Report\n\nStatus: {status}\n\nPortfolio: {portfolio}\n", encoding="utf-8")
    print(f"Exported {report}")
