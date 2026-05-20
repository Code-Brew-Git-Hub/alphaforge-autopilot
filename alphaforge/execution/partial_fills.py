from __future__ import annotations

from alphaforge.core.schemas import OrderResult, OrderStatus


def normalize_fill(result: OrderResult) -> OrderResult:
    """Ensure status matches filled vs requested quantities (ArenaGo is usually full fill)."""
    if result.status in {OrderStatus.REJECTED, OrderStatus.CANCELED, OrderStatus.FAILED}:
        return result
    req = result.requested_quantity
    filled = result.filled_quantity
    if filled <= 0:
        return result.model_copy(update={"status": OrderStatus.REJECTED, "message": result.message or "no fill"})
    if filled < req:
        return result.model_copy(update={"status": OrderStatus.PARTIALLY_FILLED})
    return result.model_copy(update={"status": OrderStatus.FILLED})
