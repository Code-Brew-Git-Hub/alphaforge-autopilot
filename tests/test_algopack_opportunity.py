from role2_market.models import AlgopackMetrics, MarketInstrumentSnapshot
from role2_market.opportunity_engine import OpportunityEngine


def _snap(**kwargs) -> MarketInstrumentSnapshot:
    base = dict(
        secid="SBER",
        trend_strength=0.5,
        volatility_20d=25.0,
        liquidity_score=0.7,
        change_pct=1.0,
    )
    base.update(kwargs)
    return MarketInstrumentSnapshot(**base)


def test_algopack_boost_when_flow_aligns_with_trend():
    with_boost = _snap(algopack=AlgopackMetrics(trade_disbalance=0.2))
    without = _snap()
    opps_boost = OpportunityEngine().detect([with_boost], min_score=0.0, max_items=1)
    opps_plain = OpportunityEngine().detect([without], min_score=0.0, max_items=1)
    assert opps_boost and opps_plain
    assert opps_boost[0].score >= opps_plain[0].score
