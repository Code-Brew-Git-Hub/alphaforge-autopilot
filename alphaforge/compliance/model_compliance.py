from __future__ import annotations

from alphaforge.core.schemas import AIModelRecord


class ModelComplianceChecker:
    def check(self, records: list[AIModelRecord]) -> tuple[bool, list[str]]:
        problems: list[str] = []
        for record in records:
            if not record.commercial_use_allowed:
                problems.append(f"{record.provider}/{record.model}: commercial use is not confirmed")
        return not problems, problems
