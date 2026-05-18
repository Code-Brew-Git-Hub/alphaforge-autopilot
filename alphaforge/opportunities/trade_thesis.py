from __future__ import annotations

from alphaforge.core.schemas import FeatureSet, MarketRegime, TradeThesis


class TradeThesisBuilder:
    """Structured trade hypothesis with invalidation rules."""

    def build(self, features: FeatureSet, regime: MarketRegime, reasons: list[str]) -> TradeThesis:
        hypothesis = (
            f"{features.symbol}: regime={regime.name}, momentum={features.momentum_score:.2f}, "
            f"trend={features.trend_score:.2f}, ret5={features.return_5:.3f}"
        )
        invalidation = [
            "momentum_score < 0.45",
            "regime turns HIGH_VOLATILITY or LOW_LIQUIDITY",
            "capital_preservation_score < 40",
        ]
        if "late_entry" in " ".join(reasons):
            invalidation.append("price fails to hold breakout level for 2 cycles")
        scenario = "Continuation if trend and liquidity persist over next cycles."
        return TradeThesis(
            symbol=features.symbol,
            hypothesis=hypothesis,
            invalidation_conditions=invalidation,
            expected_scenario=scenario,
        )
