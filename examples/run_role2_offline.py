"""Offline demo using mock MOEX data (no network)."""

from role2_market.market_analyzer import MarketAnalyzer
from role2_market.mock_client import MockMoexIssClient
from role2_market.models import Role2Input
from role2_market.pipeline import Role2Pipeline

if __name__ == "__main__":
    pipeline = Role2Pipeline(analyzer=MarketAnalyzer(client=MockMoexIssClient()))
    plan = pipeline.run(Role2Input(run_id="offline-demo", universe=["SBER", "GAZP", "LKOH"]))
    print(f"Assignments: {len(plan.assignments)}")
    for a in plan.assignments:
        print(f"  {a.secid}: {a.strategy_id.value} ({a.side.value}) weight={a.weight}")
