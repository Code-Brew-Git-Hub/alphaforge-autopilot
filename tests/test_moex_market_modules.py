from alphaforge.core.schemas import FeatureSet, MarketRegimeName, Opportunity, TradeAction
from alphaforge.market.feature_engine import FeatureEngine
from alphaforge.opportunities.alpha_score import AlphaScore
from alphaforge.opportunities.guards import OpportunityGuards
from alphaforge.opportunities.scenario_simulator import ScenarioSimulator
from alphaforge.strategies.council import StrategyCouncil
from alphaforge.strategies.health import StrategyHealthScore
from alphaforge.strategies.momentum import MomentumStrategy
from alphaforge.strategies.quarantine import StrategyQuarantine


def _feature(**kwargs) -> FeatureSet:
    base = dict(
        symbol="SBER",
        last_price=280.0,
        return_1=0.01,
        return_5=0.02,
        volatility=0.02,
        momentum_score=0.7,
        trend_score=0.65,
        volume_ratio=1.2,
        liquidity_score=0.8,
        spread_bps=15.0,
        regime=MarketRegimeName.TREND_UP,
    )
    base.update(kwargs)
    return FeatureSet(**base)


def test_alpha_score_increases_with_momentum():
    low = AlphaScore().compute(_feature(momentum_score=0.4, trend_score=0.4))
    high = AlphaScore().compute(_feature(momentum_score=0.8, trend_score=0.8))
    assert high > low


def test_fomo_guard_blocks_spike():
    guard = OpportunityGuards().evaluate(_feature(return_1=0.05, volume_ratio=2.5))
    assert guard.blocked
    assert any("fomo" in flag for flag in guard.flags)


def test_council_rejects_blocked_opportunity():
    health = StrategyHealthScore()
    quarantine = StrategyQuarantine(health)
    council = StrategyCouncil([MomentumStrategy()], quarantine)
    opp = Opportunity(
        symbol="SBER",
        action_candidate=TradeAction.HOLD,
        alpha_score=10,
        capital_preservation_score=10,
        blocked=True,
        risk_flags=["test"],
    )
    decision = council.decide([opp], {"SBER": _feature()}, top_n=1)[0]
    assert decision.final_action == TradeAction.REJECT


def test_scenario_simulator_risk_reward_for_flat_sandbox_features():
    fs = _feature(return_5=0.0, momentum_score=0.5, trend_score=0.5, volatility=0.0001)
    sim = ScenarioSimulator()
    rr = sim.risk_reward(fs, sim.expected_return(fs))
    assert rr >= 1.25


def test_feature_engine_liquidity_log_scale_for_sandbox_volumes():
    from alphaforge.core.schemas import Candle
    from alphaforge.core.clock import utc_now

    now = utc_now()
    candles = [
        Candle(
            symbol="SBER",
            timestamp=now,
            open=280.0,
            high=281.0,
            low=279.0,
            close=280.0 + i * 0.1,
            volume=10_000.0,
        )
        for i in range(8)
    ]
    features = FeatureEngine().build({"SBER": candles})
    assert len(features) == 1
    assert features[0].liquidity_score >= 0.5
    guard = OpportunityGuards().evaluate(features[0])
    assert not any(flag.startswith("liquidity_trap") for flag in guard.flags)


def test_feature_engine_sparse_marks_no_trade():
    from alphaforge.core.schemas import Candle
    from alphaforge.core.clock import utc_now

    candles = {
        "SBER": [
            Candle(symbol="SBER", timestamp=utc_now(), open=1, high=1.1, low=0.9, close=1, volume=1000)
        ]
    }
    sparse = FeatureEngine().build_sparse(candles, ["SBER"])
    assert len(sparse) == 1
    assert sparse[0].regime == MarketRegimeName.NO_TRADE
