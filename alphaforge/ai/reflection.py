from __future__ import annotations

from alphaforge.ai.prompt_templates import post_trade_review_prompt
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import LLMResult


class PostTradeReflection:
    def __init__(self, router: LLMProviderRouter | None = None) -> None:
        self.router = router or LLMProviderRouter(enabled=False)

    def review(self, trade_payload: dict) -> LLMResult:
        return self.router.complete(post_trade_review_prompt(trade_payload), task_type="post_trade_review")
