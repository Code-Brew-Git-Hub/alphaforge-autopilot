from role2_market.models import MarketInstrumentSnapshot, Side, StrategyId
from role2_market.opportunity_engine import OpportunityEngine


def test_detects_long_momentum_opportunity() -> None:
    snap = MarketInstrumentSnapshot(
        secid="SBER",
        last_price=280.0,
        change_pct=1.2,
        volatility_20d=25.0,
        avg_volume_20d=1_000_000,
        trend_strength=0.6,
        liquidity_score=0.8,
    )
    opps = OpportunityEngine().detect([snap], min_score=0.2, max_items=5)
    assert len(opps) == 1
    assert opps[0].side == Side.LONG
    assert opps[0].strategy_hint in {StrategyId.MOMENTUM, StrategyId.BREAKOUT}


def test_skips_weak_instruments() -> None:
    snap = MarketInstrumentSnapshot(
        secid="TEST",
        trend_strength=0.05,
        volatility_20d=10.0,
        liquidity_score=0.2,
    )
    opps = OpportunityEngine().detect([snap], min_score=0.5)
    assert opps == []
