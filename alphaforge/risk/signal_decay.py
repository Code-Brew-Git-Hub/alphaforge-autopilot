from __future__ import annotations

from alphaforge.core.schemas import FeatureSet


class SignalDecayMonitor:
    def is_decayed(self, entry_feature: FeatureSet, current_feature: FeatureSet) -> tuple[bool, list[str]]:
        reasons: list[str] = []
        if current_feature.momentum_score < max(0.35, entry_feature.momentum_score * 0.65):
            reasons.append("Momentum заметно ослаб")
        if current_feature.trend_score < max(0.35, entry_feature.trend_score * 0.65):
            reasons.append("Trend score заметно ослаб")
        if current_feature.volume_ratio < 0.75:
            reasons.append("Объёмное подтверждение исчезло")
        return bool(reasons), reasons
