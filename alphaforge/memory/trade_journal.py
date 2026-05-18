from __future__ import annotations

from alphaforge.core.schemas import DecisionTrace
from alphaforge.memory.storage import Storage


class TradeJournal:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.path = storage.logs_dir / "trade_journal.jsonl"

    def record_trace_summary(self, trace: DecisionTrace) -> None:
        payload = {
            "cycle_id": trace.cycle_id,
            "action": trace.trade_decision.action if trace.trade_decision else None,
            "symbol": trace.trade_decision.symbol if trace.trade_decision else None,
            "approved": trace.risk_report.approved if trace.risk_report else None,
            "order_status": trace.order_result.status if trace.order_result else None,
        }
        self.storage.append_jsonl(self.path, payload)
