from __future__ import annotations

from typing import Dict, List

from alphaforge.core.schemas import (
    CouncilDecision,
    FeatureSet,
    MarketRegimeName,
    MarketSnapshot,
    Opportunity,
    StrategySignal,
    TradeAction,
    TradeThesis,
)


def build_features(candles_by_symbol: Dict[str, list]) -> List[FeatureSet]:
    features: List[FeatureSet] = []
    for symbol, candles in candles_by_symbol.items():
        if len(candles) < 6:
            continue
        closes = [c.close for c in candles]
        volumes = [c.volume for c in candles]
        last = closes[-1]
        prev = closes[-2]
        prev5 = closes[-6]
        ret1 = (last - prev) / prev if prev else 0.0
        ret5 = (last - prev5) / prev5 if prev5 else 0.0
        avg = sum(closes[-6:]) / 6
        volatility = sum(abs(c - avg) / avg for c in closes[-6:]) / 6 if avg else 0.0
        momentum = max(0.0, min(1.0, 0.5 + ret5 * 8))
        trend = max(0.0, min(1.0, 0.5 + (last - avg) / avg * 10)) if avg else 0.5
        volume_ratio = volumes[-1] / (sum(volumes[-6:-1]) / 5) if sum(volumes[-6:-1]) else 1.0
        regime = MarketRegimeName.TREND_UP if ret5 > 0.01 else MarketRegimeName.RANGE
        if volatility > 0.035:
            regime = MarketRegimeName.HIGH_VOLATILITY
        features.append(
            FeatureSet(
                symbol=symbol,
                last_price=last,
                return_1=round(ret1, 5),
                return_5=round(ret5, 5),
                volatility=round(volatility, 5),
                momentum_score=round(momentum, 4),
                trend_score=round(trend, 4),
                volume_ratio=round(volume_ratio, 4),
                liquidity_score=0.85,
                spread_bps=20.0,
                regime=regime,
            )
        )
    return features


def rank_opportunities(features: List[FeatureSet]) -> List[Opportunity]:
    opportunities: List[Opportunity] = []
    for fs in features:
        alpha = 35 + fs.momentum_score * 30 + fs.trend_score * 20 + min(fs.volume_ratio, 2.0) * 5
        capital_preservation = 100 - min(fs.volatility * 1000, 60) - min(fs.spread_bps / 2, 30)
        risk_reward = max(0.5, 1.0 + fs.return_5 * 40)
        blocked = fs.regime in {MarketRegimeName.HIGH_VOLATILITY, MarketRegimeName.NO_TRADE}
        action = TradeAction.BUY if alpha >= 68 and not blocked else TradeAction.HOLD
        reasons = [
            f"momentum={fs.momentum_score:.2f}",
            f"trend={fs.trend_score:.2f}",
            f"regime={fs.regime}",
        ]
        risk_flags = []
        if blocked:
            risk_flags.append("blocked_by_regime")
        thesis = TradeThesis(
            symbol=fs.symbol,
            hypothesis="Momentum and trend conditions are above baseline for mock pipeline.",
            invalidation_conditions=["momentum_score < 0.50", "regime turns HIGH_VOLATILITY"],
            expected_scenario="Continuation over the next cycles if trend persists.",
        )
        opportunities.append(
            Opportunity(
                symbol=fs.symbol,
                action_candidate=action,
                alpha_score=round(max(0, min(100, alpha)), 2),
                capital_preservation_score=round(max(0, min(100, capital_preservation)), 2),
                expected_return=fs.return_5,
                risk_reward=round(risk_reward, 2),
                thesis=thesis,
                reasons=reasons,
                risk_flags=risk_flags,
                blocked=blocked,
            )
        )
    return sorted(opportunities, key=lambda item: item.alpha_score, reverse=True)


def mock_council_votes(opportunities: List[Opportunity], top_n: int = 5) -> List[CouncilDecision]:
    decisions: List[CouncilDecision] = []
    for opportunity in opportunities[:top_n]:
        action = opportunity.action_candidate
        confidence = min(0.95, opportunity.alpha_score / 100)
        signals = [
            StrategySignal(
                strategy_name="momentum",
                symbol=opportunity.symbol,
                action=action,
                confidence=confidence,
                reason="Mock momentum strategy follows Alpha Score baseline.",
                stop_loss=None,
                take_profit=None,
            )
        ]
        decisions.append(
            CouncilDecision(
                symbol=opportunity.symbol,
                final_action=action,
                confidence=confidence,
                conflict_level="LOW",
                signals=signals,
                reason="Initial scaffold council decision.",
            )
        )
    return decisions


def run_legacy_analysis(snapshot: MarketSnapshot) -> tuple[List[Opportunity], List[CouncilDecision]]:
    features = build_features(snapshot.candles)
    opportunities = rank_opportunities(features)
    return opportunities, mock_council_votes(opportunities)
