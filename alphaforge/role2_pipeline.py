from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from alphaforge.core.schemas import (
    CouncilDecision,
    FeatureSet,
    MarketRegime,
    MarketRegimeName,
    MarketSnapshot,
    Opportunity,
    PortfolioState,
    TradeAction,
    TradeThesis,
)
from alphaforge.market.feature_engine import FeatureEngine
from alphaforge.market.market_map import MarketMap
from alphaforge.market.regime_detector import RegimeDetector
from alphaforge.market.sector_rotation import SectorRotationBrain
from alphaforge.market.session_state import TradingSessionStateMachine
from alphaforge.market.universe_scanner import UniverseScanner
from alphaforge.market.volatility_shock import VolatilityShockDetector
from alphaforge.opportunities.radar import OpportunityRadar
from alphaforge.opportunities.ranking import OpportunityRanking
from alphaforge.role2_export import export_role2_snapshot
from alphaforge.strategies.breakout import BreakoutStrategy
from alphaforge.strategies.council import StrategyCouncil
from alphaforge.strategies.defensive_exit import DefensiveExitStrategy
from alphaforge.strategies.health import StrategyHealthScore
from alphaforge.strategies.mean_reversion import MeanReversionStrategy
from alphaforge.strategies.momentum import MomentumStrategy
from alphaforge.strategies.quarantine import StrategyQuarantine
from alphaforge.strategies.trend_pullback import TrendPullbackStrategy


@dataclass
class Role2Result:
    features: List[FeatureSet]
    opportunities: List[Opportunity]
    council_decisions: List[CouncilDecision]
    global_regime: MarketRegime
    market_map_summary: str = ""
    rejections: List[str] = field(default_factory=list)
    sector_scores: Dict[str, float] = field(default_factory=dict)
    session_snapshot: Dict[str, Any] = field(default_factory=dict)
    volatility_shocks: List[Dict[str, Any]] = field(default_factory=list)
    symbol_regimes: Dict[str, MarketRegime] = field(default_factory=dict)


class Role2Pipeline:
    """Role 2 orchestrator: market -> opportunities -> strategy council."""

    def __init__(self, configs: Dict[str, Dict[str, Any]], bus_dir: str = "bus") -> None:
        universe = configs.get("universe", {})
        strategies_cfg = configs.get("strategies", {})
        self._bus_dir = bus_dir
        self._scanner = UniverseScanner(universe)
        self._sector_by_symbol = {
            str(item["symbol"]): str(item.get("sector", "unknown")) for item in universe.get("assets", [])
        }
        self._feature_engine = FeatureEngine()
        self._regime_detector = RegimeDetector()
        self._session_sm = TradingSessionStateMachine()
        self._radar = OpportunityRadar(self._sector_by_symbol)
        self._ranking = OpportunityRanking()
        self._volatility = VolatilityShockDetector()
        self._sector_rotation = SectorRotationBrain()
        self._health = StrategyHealthScore()
        self._quarantine = StrategyQuarantine(self._health)
        self._strategies = self._build_strategies(strategies_cfg.get("strategies", {}))
        self._council = StrategyCouncil(
            self._strategies,
            self._quarantine,
            confidence_threshold=float(strategies_cfg.get("confidence_threshold", 0.60)),
        )
        self._min_alpha = float(strategies_cfg.get("min_alpha", 62.0))
        self._min_preservation = float(strategies_cfg.get("min_preservation", 35.0))
        self._top_opportunities = int(strategies_cfg.get("top_opportunities", 10))
        self._top_council = int(strategies_cfg.get("top_council", 5))

    @staticmethod
    def _build_strategies(raw: Dict[str, Any]) -> list:
        defaults = {
            "momentum": {"enabled": True},
            "breakout": {"enabled": True},
            "trend_pullback": {"enabled": True},
            "mean_reversion": {"enabled": True},
            "defensive_exit": {"enabled": True},
        }
        mapping = {
            "momentum": MomentumStrategy,
            "breakout": BreakoutStrategy,
            "trend_pullback": TrendPullbackStrategy,
            "mean_reversion": MeanReversionStrategy,
            "defensive_exit": DefensiveExitStrategy,
        }
        return [cls({**defaults.get(name, {}), **raw.get(name, {})}) for name, cls in mapping.items()]

    def process(
        self,
        snapshot: MarketSnapshot,
        portfolio: PortfolioState | None = None,
        cycle_id: str | None = None,
        export_bus: bool = True,
    ) -> Role2Result:
        portfolio = portfolio or PortfolioState(cash=0, total_value=0)
        instruments = self._scanner.scan(snapshot)
        expected_symbols = [inst.symbol for inst in instruments]
        candles = self._scanner.filter_candles(snapshot)

        features = self._feature_engine.build(candles)
        features.extend(self._feature_engine.build_sparse(candles, expected_symbols))
        features = self._dedupe_features(features)

        symbol_regimes = self._regime_detector.detect_all(features)
        global_regime = self._regime_detector.detect_global(features)
        session = self._session_sm.evaluate(snapshot.timestamp)
        shocks = self._volatility.detect(features)
        sector_scores = self._sector_rotation.rank_sectors(features, self._sector_by_symbol)
        market_map = MarketMap.build(features, global_regime, self._sector_by_symbol, expected_symbols)

        rejections: List[str] = []
        if global_regime.name == MarketRegimeName.NO_TRADE:
            rejections.append(f"global_regime=NO_TRADE: {global_regime.reason}")
        if market_map.no_data_symbols:
            rejections.append(f"NO_DATA: {','.join(market_map.no_data_symbols)}")
        if shocks:
            rejections.append(f"volatility_shocks={len(shocks)}")
        if not session.allow_new_entries:
            rejections.append(f"session_blocked: {session.phase.value}")

        opportunities = self._radar.scan(
            features,
            symbol_regimes,
            session,
            min_alpha=self._min_alpha,
            min_preservation=self._min_preservation,
        )
        opportunities.extend(self._no_data_opportunities(market_map.no_data_symbols))
        ranked = self._ranking.rank(opportunities, top_n=self._top_opportunities)

        features_by_symbol = {f.symbol: f for f in features}
        context = self._build_context(portfolio, snapshot)
        council = self._council.decide(
            ranked,
            features_by_symbol,
            top_n=self._top_council,
            context=context,
        )
        self._update_strategy_health(council, ranked)

        if sector_scores:
            leaders = self._sector_rotation.leading_sectors(sector_scores)
            rejections.append(f"sector_leaders={leaders}")

        result = Role2Result(
            features=features,
            opportunities=ranked,
            council_decisions=council,
            global_regime=global_regime,
            market_map_summary=market_map.summary(),
            rejections=rejections,
            sector_scores=sector_scores,
            session_snapshot={
                "phase": session.phase.value,
                "allow_new_entries": session.allow_new_entries,
                "reason": session.reason,
            },
            volatility_shocks=[
                {"symbol": s.symbol, "severity": s.severity, "reason": s.reason} for s in shocks
            ],
            symbol_regimes=symbol_regimes,
        )

        if export_bus and cycle_id:
            export_role2_snapshot(result, cycle_id, bus_dir=self._bus_dir)
        return result

    @staticmethod
    def _dedupe_features(features: List[FeatureSet]) -> List[FeatureSet]:
        by_symbol: Dict[str, FeatureSet] = {}
        for item in features:
            by_symbol[item.symbol] = item
        return list(by_symbol.values())

    @staticmethod
    def _build_context(portfolio: PortfolioState, snapshot: MarketSnapshot) -> Dict[str, Any]:
        positions = {p.symbol: p for p in portfolio.positions}
        return {
            "positions": positions,
            "latest_prices": snapshot.latest_prices,
            "cash": portfolio.cash,
            "total_value": portfolio.total_value,
        }

    @staticmethod
    def _no_data_opportunities(symbols: List[str]) -> List[Opportunity]:
        items: List[Opportunity] = []
        for symbol in symbols:
            items.append(
                Opportunity(
                    symbol=symbol,
                    action_candidate=TradeAction.REJECT,
                    alpha_score=0.0,
                    capital_preservation_score=0.0,
                    expected_return=0.0,
                    risk_reward=0.0,
                    thesis=TradeThesis(
                        symbol=symbol,
                        hypothesis="Insufficient candle history for reliable features.",
                        invalidation_conditions=["await_min_bars"],
                        expected_scenario="NO_TRADE until data quality improves.",
                    ),
                    reasons=["NO_DATA"],
                    risk_flags=["NO_DATA", "insufficient_history"],
                    blocked=True,
                )
            )
        return items

    def _update_strategy_health(
        self,
        council: List[CouncilDecision],
        opportunities: List[Opportunity],
    ) -> None:
        opp_by_symbol = {o.symbol: o for o in opportunities}
        for decision in council:
            opp = opp_by_symbol.get(decision.symbol)
            positive = (
                decision.final_action == TradeAction.BUY
                and opp is not None
                and not opp.blocked
                and decision.confidence >= 0.55
            )
            for signal in decision.signals:
                self._health.record(signal.strategy_name, positive)
