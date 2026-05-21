from __future__ import annotations

from role2_market.config import settings
from role2_market.models import MarketInstrumentSnapshot, Opportunity, Side, StrategyId


class OpportunityEngine:
    """Rank instruments and emit trade opportunities for downstream agents."""

    def detect(
        self,
        snapshots: list[MarketInstrumentSnapshot],
        min_score: float | None = None,
        max_items: int | None = None,
    ) -> list[Opportunity]:
        min_score = settings.min_opportunity_score if min_score is None else min_score
        max_items = settings.max_opportunities if max_items is None else max_items
        candidates: list[Opportunity] = []

        for snap in snapshots:
            if snap.trend_strength is None or snap.volatility_20d is None:
                continue

            momentum_score = abs(snap.trend_strength) * (snap.liquidity_score or 0.5)
            vol_penalty = min(1.0, snap.volatility_20d / 80.0)
            score = max(0.0, min(1.0, momentum_score * (1.0 - 0.35 * vol_penalty)))
            score = self._apply_algopack_boost(score, snap)

            if score < min_score:
                continue

            side = Side.LONG if snap.trend_strength >= 0 else Side.SHORT
            strategy_hint = self._strategy_hint(snap)
            rationale = self._build_rationale(snap)

            stop_pct = max(1.5, min(8.0, (snap.volatility_20d or 20) * 0.25))
            tp_pct = stop_pct * 1.8

            last = snap.last_price or 0.0
            entry_zone = None
            if last > 0:
                band = last * 0.003
                entry_zone = (round(last - band, 4), round(last + band, 4))

            candidates.append(
                Opportunity(
                    secid=snap.secid,
                    side=side,
                    score=round(score, 4),
                    rationale=rationale,
                    strategy_hint=strategy_hint,
                    entry_zone=entry_zone,
                    stop_loss_pct=round(stop_pct, 2),
                    take_profit_pct=round(tp_pct, 2),
                )
            )

        candidates.sort(key=lambda o: o.score, reverse=True)
        return candidates[:max_items]

    @staticmethod
    def _apply_algopack_boost(score: float, snap: MarketInstrumentSnapshot) -> float:
        metrics = snap.algopack
        if metrics is None or snap.trend_strength is None:
            return score
        disb = metrics.trade_disbalance
        if disb is None:
            return score
        aligned = (snap.trend_strength >= 0 and disb > 0.08) or (snap.trend_strength < 0 and disb < -0.08)
        if aligned:
            return min(1.0, score * 1.1)
        if abs(disb) > 0.25 and not aligned:
            return score * 0.92
        return score

    @staticmethod
    def _build_rationale(snap: MarketInstrumentSnapshot) -> str:
        parts = [
            f"trend={snap.trend_strength:+.2f}",
            f"vol={snap.volatility_20d:.1f}%",
            f"liq={snap.liquidity_score or 0:.2f}",
            f"d1={snap.change_pct or 0:+.2f}%",
        ]
        if snap.algopack and snap.algopack.trade_disbalance is not None:
            parts.append(f"disb={snap.algopack.trade_disbalance:+.2f}")
        if snap.algopack and snap.algopack.ob_imbalance_vol is not None:
            parts.append(f"ob_imb={snap.algopack.ob_imbalance_vol:+.2f}")
        return ", ".join(parts)

    @staticmethod
    def _strategy_hint(snap: MarketInstrumentSnapshot) -> StrategyId:
        vol = snap.volatility_20d or 0.0
        trend = abs(snap.trend_strength or 0.0)
        change = abs(snap.change_pct or 0.0)

        if change > 2.5 and vol > 35:
            return StrategyId.BREAKOUT
        if trend < 0.25 and vol < 45:
            return StrategyId.MEAN_REVERSION
        if trend >= 0.25:
            return StrategyId.MOMENTUM
        return StrategyId.HOLD
