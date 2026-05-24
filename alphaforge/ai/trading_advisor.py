from __future__ import annotations

import re
from typing import Any

from pydantic import Field, field_validator

from alphaforge.ai.context_builder import build_trading_context
from alphaforge.ai.json_validator import JSONValidator
from alphaforge.ai.prompt_templates import trading_decision_prompt
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import (
    CouncilDecision,
    LLMResult,
    Opportunity,
    PortfolioState,
    RiskMode,
    StrictModel,
    TradeAction,
    TradeDecision,
    TurnoverState,
)
from alphaforge.execution.position_manager import PositionManager


class LLMTradeProposal(StrictModel):
    action: TradeAction
    symbol: str | None = None
    quantity: int = Field(ge=0, default=0)
    reason: str = ""
    confidence: float = Field(ge=0, le=1, default=0.5)

    @field_validator("action", mode="before")
    @classmethod
    def normalize_action(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("quantity", mode="before")
    @classmethod
    def normalize_quantity(cls, value: object) -> object:
        if isinstance(value, float):
            return int(value)
        return value


def _extract_json_text(content: str) -> str:
    text = content.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


class LLMTradingAdvisor:
    """LLM makes the trade decision; algorithms only supply structured context."""

    def __init__(self, router: LLMProviderRouter) -> None:
        self.router = router
        self.validator = JSONValidator()

    def decide(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: list[Opportunity],
        council_decisions: list[CouncilDecision],
        latest_prices: dict[str, float],
        allowed_symbols: list[str],
        risk_mode: RiskMode,
        daily_drawdown: float,
        portfolio_heat: float,
        turnover_state: TurnoverState,
        algorithm_hint: dict[str, Any] | None = None,
        algopack_by_symbol: dict[str, dict[str, Any]] | None = None,
    ) -> tuple[TradeDecision | None, LLMResult]:
        context = build_trading_context(
            portfolio=portfolio,
            opportunities=opportunities,
            council_decisions=council_decisions,
            latest_prices=latest_prices,
            allowed_symbols=allowed_symbols,
            risk_mode=risk_mode,
            daily_drawdown=daily_drawdown,
            portfolio_heat=portfolio_heat,
            turnover_state=turnover_state,
            algorithm_hint=algorithm_hint,
            algopack_by_symbol=algopack_by_symbol,
        )
        prompt = trading_decision_prompt(context)
        llm_result = self.router.complete(prompt, task_type="trading_decision", estimated_cost_rub=2.0)
        if llm_result.fallback_used:
            return None, llm_result
        if not llm_result.success or not llm_result.content.strip():
            error = llm_result.error or "Empty or failed LLM response"
            return None, llm_result.model_copy(update={"error": error})

        ok, proposal, err = self.validator.validate_model(_extract_json_text(llm_result.content), LLMTradeProposal)
        if not ok or proposal is None:
            llm_result = llm_result.model_copy(
                update={
                    "success": False,
                    "error": err or "Invalid JSON from LLM",
                    "fallback_used": True,
                }
            )
            return None, llm_result

        decision = self._proposal_to_decision(cycle_id, proposal, portfolio, latest_prices, allowed_symbols)
        reason = f"[LLM conf={proposal.confidence:.2f}] {proposal.reason}"
        return decision.model_copy(update={"reason": reason}), llm_result

    @staticmethod
    def _proposal_to_decision(
        cycle_id: str,
        proposal: LLMTradeProposal,
        portfolio: PortfolioState,
        latest_prices: dict[str, float],
        allowed_symbols: list[str],
    ) -> TradeDecision:
        action = TradeAction(str(proposal.action))
        symbol = (proposal.symbol or "").strip().upper() or None
        quantity = max(0, int(proposal.quantity))

        if action == TradeAction.HOLD:
            return TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason=proposal.reason)
        if action == TradeAction.REJECT:
            return TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason=proposal.reason)

        if not symbol or symbol not in allowed_symbols:
            return TradeDecision(
                cycle_id=cycle_id,
                action=TradeAction.HOLD,
                reason=f"LLM invalid symbol {symbol!r}",
            )

        price = PositionManager.resolve_market_price(symbol, portfolio, latest_prices)
        if price <= 0:
            return TradeDecision(
                cycle_id=cycle_id,
                symbol=symbol,
                action=TradeAction.HOLD,
                reason=f"No price for {symbol}",
            )

        if action in {TradeAction.BUY, TradeAction.ADD} and quantity <= 0:
            return TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason="LLM BUY without quantity")

        if action in {TradeAction.SELL, TradeAction.REDUCE, TradeAction.CLOSE}:
            held = next((p for p in portfolio.positions if p.symbol == symbol), None)
            if not held or held.quantity <= 0:
                return TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason=f"No position to {action} for {symbol}",
                )
            if quantity <= 0:
                quantity = held.quantity if action == TradeAction.CLOSE else max(1, held.quantity // 2)
            quantity = min(quantity, held.quantity)

        return TradeDecision(
            cycle_id=cycle_id,
            symbol=symbol,
            action=action,
            quantity=quantity,
            price=price,
            reason=proposal.reason,
        )
