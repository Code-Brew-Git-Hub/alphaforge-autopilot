from __future__ import annotations

from dataclasses import dataclass

from alphaforge.core.schemas import OrderResult, OrderStatus


@dataclass
class OrderQualityReport:
    score: float
    notes: list[str]


def analyze_order_quality(result: OrderResult) -> OrderQualityReport:
    """Lightweight quality signal for execution telemetry (not investment advice)."""
    notes: list[str] = []
    if result.status != OrderStatus.FILLED:
        notes.append(f"status={result.status}")
        return OrderQualityReport(score=0.2, notes=notes or ["non-fill"])
    if not result.avg_fill_price or result.avg_fill_price <= 0:
        notes.append("missing_avg_price")
        return OrderQualityReport(score=0.5, notes=notes)
    if result.filled_quantity < result.requested_quantity:
        notes.append("under_fill")
        return OrderQualityReport(score=0.65, notes=notes)
    notes.append("full_fill")
    return OrderQualityReport(score=1.0, notes=notes)
