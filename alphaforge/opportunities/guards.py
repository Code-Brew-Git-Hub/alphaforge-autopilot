from __future__ import annotations

from dataclasses import dataclass

from alphaforge.core.schemas import FeatureSet, MarketRegimeName


@dataclass(frozen=True)
class GuardResult:
    blocked: bool
    flags: list[str]


class OpportunityGuards:
    """FOMO, late entry, false breakout, liquidity trap detectors."""

    def evaluate(self, features: FeatureSet) -> GuardResult:
        flags: list[str] = []
        if features.return_1 > 0.03 and features.volume_ratio > 2.2:
            flags.append("fomo_guard: sharp 1-bar rally on volume spike")
        if features.return_5 > 0.05 and features.momentum_score > 0.85:
            flags.append("late_entry: extended 5-bar move")
        if features.regime == MarketRegimeName.BREAKOUT and features.volume_ratio < 1.0:
            flags.append("false_breakout: breakout regime without volume confirmation")
        if features.regime == MarketRegimeName.LOW_LIQUIDITY or features.liquidity_score < 0.25:
            flags.append("liquidity_trap: weak liquidity")
        if features.spread_bps > 45:
            flags.append("wide_spread")
        blocked = any(
            flag.startswith(
                ("fomo_guard", "false_breakout", "liquidity_trap", "late_entry")
            )
            for flag in flags
        )
        return GuardResult(blocked=blocked, flags=flags)
