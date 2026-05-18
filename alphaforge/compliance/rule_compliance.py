from __future__ import annotations

from alphaforge.compliance.model_compliance import ModelComplianceChecker
from alphaforge.compliance.model_registry import ModelRegistry
from alphaforge.core.schemas import RuleCheckResult, StagePolicy, TurnoverState
from alphaforge.competition.rule_guard import CompetitionRuleGuard


class RuleComplianceService:
    def __init__(self, model_registry: ModelRegistry | None = None) -> None:
        self.model_registry = model_registry or ModelRegistry()
        self.model_checker = ModelComplianceChecker()
        self.rule_guard = CompetitionRuleGuard()

    def check_all(self, policy: StagePolicy, turnover: TurnoverState, storage_root: str = "/data", uses_remote_portfolio_control: bool = False) -> RuleCheckResult:
        models_ok, model_problems = self.model_checker.check(self.model_registry.all())
        result = self.rule_guard.check(
            policy=policy,
            turnover_state=turnover,
            commercial_licenses_ok=models_ok,
            uses_remote_portfolio_control=uses_remote_portfolio_control,
            storage_root=storage_root,
        )
        if model_problems:
            result.violations.extend(model_problems)
            result.checks["model_compliance"] = "FAIL"
            result.compliant = False
        else:
            result.checks["model_compliance"] = "PASS"
        return result
