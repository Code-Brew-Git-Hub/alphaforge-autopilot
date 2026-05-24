from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from moex_market.config import settings
from moex_market.market_analyzer import MarketAnalyzer
from moex_market.models import (
    MarketStatePayload,
    OpportunitiesPayload,
    MarketRunInput,
    StrategyPlanPayload,
)
from moex_market.opportunity_engine import OpportunityEngine
from moex_market.strategy_engine import StrategyEngine


class MoexBusPipeline:
    """
    Lightweight MOEX market data bus writer (ISS/ALGOPACK CLI).

    Autonomous trading uses ``alphaforge.market_analysis_pipeline.MarketAnalysisPipeline``.
    """

    def __init__(
        self,
        analyzer: MarketAnalyzer | None = None,
        opportunity_engine: OpportunityEngine | None = None,
        strategy_engine: StrategyEngine | None = None,
        bus_dir: Path | None = None,
    ) -> None:
        self._analyzer = analyzer or MarketAnalyzer()
        self._opportunities = opportunity_engine or OpportunityEngine()
        self._strategies = strategy_engine or StrategyEngine()
        self._bus_dir = bus_dir or settings.bus_dir

    def run(self, role_input: MarketRunInput | None = None) -> StrategyPlanPayload:
        role_input = role_input or MarketRunInput()
        run_id = role_input.run_id or str(uuid.uuid4())
        as_of = role_input.as_of or datetime.now(timezone.utc)

        universe = role_input.universe or settings.default_universe
        snapshots = self._analyzer.analyze_universe(universe)
        opportunities = self._opportunities.detect(snapshots, min_score=role_input.min_opportunity_score)
        assignments = self._strategies.build_plan(opportunities, role_input)

        market_payload = MarketStatePayload(
            run_id=run_id,
            as_of=as_of,
            board=settings.board,
            instruments=snapshots,
        )
        opp_payload = OpportunitiesPayload(run_id=run_id, as_of=as_of, opportunities=opportunities)
        plan_payload = StrategyPlanPayload(
            run_id=run_id,
            as_of=as_of,
            assignments=assignments,
            meta={
                "universe_size": len(universe),
                "opportunities_count": len(opportunities),
                "board": settings.board,
                "data_source": type(self._analyzer._client).__name__,
            },
        )

        self._publish(run_id, market_payload, opp_payload, plan_payload)
        return plan_payload

    def _publish(
        self,
        run_id: str,
        market: MarketStatePayload,
        opportunities: OpportunitiesPayload,
        plan: StrategyPlanPayload,
    ) -> None:
        self._bus_dir.mkdir(parents=True, exist_ok=True)
        files = {
            f"moex_market_state_{run_id}.json": market,
            f"moex_opportunities_{run_id}.json": opportunities,
            f"moex_strategy_plan_{run_id}.json": plan,
            "moex_market_state_latest.json": market,
            "moex_opportunities_latest.json": opportunities,
            "moex_strategy_plan_latest.json": plan,
        }
        for name, payload in files.items():
            path = self._bus_dir / name
            path.write_text(
                json.dumps(payload.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    @staticmethod
    def load_input(path: Path) -> MarketRunInput:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return MarketRunInput.model_validate(raw)


