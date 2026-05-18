from __future__ import annotations


class MistakePatternDetector:
    def detect(self, recent_reviews: list[dict[str, object]]) -> list[str]:
        patterns: list[str] = []
        late_entries = sum(1 for review in recent_reviews if review.get("late_entry"))
        false_breakouts = sum(1 for review in recent_reviews if review.get("false_breakout"))
        if late_entries >= 3:
            patterns.append("Повторяются поздние входы")
        if false_breakouts >= 3:
            patterns.append("Повторяются ложные пробои")
        return patterns
