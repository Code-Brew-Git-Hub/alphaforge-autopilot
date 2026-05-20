from __future__ import annotations

from alphaforge.ai.prompt_templates import decision_explanation_prompt
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import DecisionTrace, LLMResult


class AIAnalyst:
    def __init__(self, router: LLMProviderRouter | None = None) -> None:
        self.router = router or LLMProviderRouter(enabled=False)

    def explain_decision(self, trace: DecisionTrace) -> LLMResult:
        payload = trace.model_dump(mode="json", exclude={"market_snapshot"})
        return self.router.complete(decision_explanation_prompt(payload), task_type="decision_explanation")
