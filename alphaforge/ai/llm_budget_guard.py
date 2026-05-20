from __future__ import annotations

from alphaforge.core.schemas import LLMBudgetState


class LLMBudgetGuard:
    def __init__(self, budget_limit_rub: float = 6000.0) -> None:
        self.state = LLMBudgetState(budget_limit_rub=budget_limit_rub, remaining_rub=budget_limit_rub)

    def can_call(self, estimated_cost_rub: float = 1.0) -> LLMBudgetState:
        remaining = self.state.budget_limit_rub - self.state.spent_rub
        allow = remaining >= estimated_cost_rub
        self.state.remaining_rub = max(0.0, remaining)
        self.state.allow_call = allow
        self.state.reason = "PASS" if allow else "LLM budget exhausted or too low"
        return self.state

    def record(self, actual_cost_rub: float) -> LLMBudgetState:
        self.state.spent_rub += max(0.0, actual_cost_rub)
        self.state.calls_count += 1
        return self.can_call(0.0)
