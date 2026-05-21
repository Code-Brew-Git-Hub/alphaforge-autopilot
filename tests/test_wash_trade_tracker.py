from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.competition.wash_trade_tracker import WashTradeTracker
from alphaforge.core.schemas import OrderResult, OrderSide, OrderStatus


def test_wash_tracker_detects_fast_round_trips():
    tracker = WashTradeTracker()
    for _ in range(9):
        tracker.record(
            OrderResult(
                client_order_id=f"c-buy-{_}",
                broker_order_id="1",
                status=OrderStatus.FILLED,
                symbol="SBER",
                side=OrderSide.BUY,
                requested_quantity=1,
                filled_quantity=1,
                avg_fill_price=100.0,
            )
        )
        tracker.record(
            OrderResult(
                client_order_id=f"c-sell-{_}",
                broker_order_id="2",
                status=OrderStatus.FILLED,
                symbol="SBER",
                side=OrderSide.SELL,
                requested_quantity=1,
                filled_quantity=1,
                avg_fill_price=100.0,
            )
        )
    trips, avg_hold = tracker.round_trip_stats()
    warn, _ = TurnoverGovernor().artificial_turnover_warning(trips, avg_hold)
    assert trips >= 8
    assert warn
