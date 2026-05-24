from moex_market.market_analyzer import MarketAnalyzer
from moex_market.mock_client import MockMoexIssClient
from moex_market.models import MarketRunInput, StrategyId
from moex_market.opportunity_engine import OpportunityEngine
from moex_market.pipeline import MoexBusPipeline
from moex_market.strategy_engine import StrategyEngine


def test_opportunity_engine_returns_ranked_list():
    analyzer = MarketAnalyzer(client=MockMoexIssClient())
    snapshots = analyzer.analyze_universe(["SBER", "GAZP", "LKOH"])
    opps = OpportunityEngine().detect(snapshots, min_score=0.0, max_items=5)
    assert opps
    scores = [o.score for o in opps]
    assert scores == sorted(scores, reverse=True)


def test_strategy_engine_respects_preferred_strategies():
    analyzer = MarketAnalyzer(client=MockMoexIssClient())
    snapshots = analyzer.analyze_universe(["SBER", "GAZP"])
    opps = OpportunityEngine().detect(snapshots, min_score=0.0)
    plan = StrategyEngine().build_plan(
        opps,
        MarketRunInput(preferred_strategies=[StrategyId.MOMENTUM], risk_budget=0.8),
    )
    assert plan
    assert all(a.strategy_id == StrategyId.MOMENTUM for a in plan)
    assert sum(a.weight for a in plan) <= 1.01


def test_pipeline_writes_bus_files(tmp_path):
    pipeline = MoexBusPipeline(
        analyzer=MarketAnalyzer(client=MockMoexIssClient()),
        bus_dir=tmp_path,
    )
    plan = pipeline.run(
        MarketRunInput(run_id="test-run", universe=["SBER", "GAZP"], min_opportunity_score=0.0)
    )
    assert (tmp_path / "moex_strategy_plan_latest.json").exists()
    assert plan.run_id == "test-run"
    assert plan.assignments
