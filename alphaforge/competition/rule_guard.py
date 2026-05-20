from __future__ import annotations

from alphaforge.core.schemas import CompetitionStage, RuleCheckResult, StagePolicy, TurnoverState


class CompetitionRuleGuard:
    def check(
        self,
        policy: StagePolicy,
        turnover_state: TurnoverState,
        commercial_licenses_ok: bool = True,
        uses_remote_portfolio_control: bool = False,
        storage_root: str = "/data",
    ) -> RuleCheckResult:
        checks: dict[str, str] = {}
        violations: list[str] = []
        if policy.stage == CompetitionStage.STAGE_2_AUTONOMOUS and uses_remote_portfolio_control:
            checks["remote_portfolio_control"] = "FAIL"
            violations.append("На этапе 2 запрещено удалённое управление портфелем")
        else:
            checks["remote_portfolio_control"] = "PASS"

        if not commercial_licenses_ok:
            checks["commercial_licenses"] = "FAIL"
            violations.append("Есть модели/технологии без подтверждённой коммерческой лицензии")
        else:
            checks["commercial_licenses"] = "PASS"

        if not storage_root.startswith("/data") and policy.stage == CompetitionStage.STAGE_2_AUTONOMOUS:
            checks["persistent_storage"] = "WARN"
        else:
            checks["persistent_storage"] = "PASS"

        checks["turnover_tracking"] = "PASS" if turnover_state.target_rub > 0 else "FAIL"
        if turnover_state.target_rub <= 0:
            violations.append("Некорректная цель оборота")
        return RuleCheckResult(compliant=not violations, checks=checks, violations=violations)
