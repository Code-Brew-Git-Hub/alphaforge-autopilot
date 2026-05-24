from pathlib import Path

from alphaforge.brokers.mock import MockBroker
from alphaforge.core.config import ConfigLoader
from alphaforge.core.schemas import TradeAction
from alphaforge.market_analysis_pipeline import MarketAnalysisPipeline


def test_market_analysis_pipeline_processes_universe(tmp_path: Path):
    configs = ConfigLoader().load_all()
    broker = MockBroker(assets=configs["universe"]["assets"])
    snapshot = broker.get_market_data("test-cycle")
    portfolio = broker.get_portfolio()
    pipeline = MarketAnalysisPipeline(configs, bus_dir=str(tmp_path / "bus"))
    result = pipeline.process(snapshot, portfolio, cycle_id="t1", export_bus=True)

    assert len(result.features) > 0
    assert len(result.opportunities) <= 10
    assert result.global_regime.name
    assert (tmp_path / "bus" / "market_snapshot_latest.json").exists()


def test_opportunity_has_thesis_and_scores():
    configs = ConfigLoader().load_all()
    broker = MockBroker(assets=configs["universe"]["assets"])
    snapshot = broker.get_market_data("test-cycle")
    result = MarketAnalysisPipeline(configs).process(snapshot, export_bus=False)
    if result.opportunities:
        opp = result.opportunities[0]
        assert opp.alpha_score >= 0
        assert opp.thesis is not None
        assert opp.reasons


def test_council_outputs_for_top_ranked(tmp_path: Path):
    configs = ConfigLoader().load_all()
    broker = MockBroker(assets=configs["universe"]["assets"])
    snapshot = broker.get_market_data("test-cycle")
    result = MarketAnalysisPipeline(configs, bus_dir=str(tmp_path / "bus")).process(
        snapshot, broker.get_portfolio(), cycle_id="t2"
    )
    assert len(result.council_decisions) <= 5
    for decision in result.council_decisions:
        assert decision.symbol
        assert decision.final_action in {TradeAction.BUY, TradeAction.HOLD, TradeAction.REJECT, TradeAction.REDUCE}
