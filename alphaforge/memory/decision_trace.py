from __future__ import annotations

from alphaforge.core.schemas import DecisionTrace
from alphaforge.memory.storage import Storage


class DecisionTraceWriter:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.path = storage.traces_dir / "decision_traces.jsonl"

    def save(self, trace: DecisionTrace) -> None:
        self.storage.append_jsonl(self.path, trace)
        if trace.portfolio_state:
            self.storage.insert("portfolio_snapshots", trace.portfolio_state, cycle_id=trace.cycle_id)
        if trace.top_opportunities:
            self.storage.insert("opportunities", [o.model_dump(mode="json") for o in trace.top_opportunities], cycle_id=trace.cycle_id)
        if trace.risk_report:
            self.storage.insert(
                "risk_reports",
                trace.risk_report,
                cycle_id=trace.cycle_id,
                approved=trace.risk_report.approved,
            )
        if trace.trade_decision:
            self.storage.insert(
                "decisions",
                trace.trade_decision,
                cycle_id=trace.cycle_id,
                action=trace.trade_decision.action,
                symbol=trace.trade_decision.symbol,
            )
        if trace.order_result:
            self.storage.insert(
                "orders",
                trace.order_result,
                cycle_id=trace.cycle_id,
                symbol=trace.order_result.symbol,
                status=trace.order_result.status,
            )
        if trace.agent_status:
            self.storage.save_agent_status(trace.agent_status)
