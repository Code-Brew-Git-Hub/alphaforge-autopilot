from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from alphaforge.ai.context_builder import build_trading_context
from alphaforge.ai.json_validator import JSONValidator, extract_json_text
from alphaforge.ai.prompt_templates import trading_decision_prompt
from alphaforge.ai.provider_router import LLMProviderRouter
from alphaforge.core.schemas import (
    Candle,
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
from alphaforge.market.market_price import conservative_market_price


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
        max_position_size: float = 0.20,
        candles_by_symbol: dict[str, list[Candle]] | None = None,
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

        ok, proposal, err = self.validator.validate_model(extract_json_text(llm_result.content), LLMTradeProposal)
        if not ok or proposal is None:
            llm_result = llm_result.model_copy(
                update={
                    "success": False,
                    "error": err or "Invalid JSON from LLM",
                    "fallback_used": True,
                }
            )
            return None, llm_result

        decision = self._proposal_to_decision(
            cycle_id,
            proposal,
            portfolio,
            latest_prices,
            allowed_symbols,
            max_position_size=max_position_size,
            candles_by_symbol=candles_by_symbol,
        )
        reason = f"[LLM conf={proposal.confidence:.2f}] {proposal.reason}"
        return decision.model_copy(update={"reason": reason}), llm_result

    @staticmethod
    def _cap_buy_quantity(
        quantity: int,
        price: float,
        portfolio: PortfolioState,
        *,
        max_position_size: float,
    ) -> int:
        if price <= 0 or quantity <= 0:
            return 0
        max_by_cash = int(portfolio.cash / price)
        max_by_position = max(1, int((portfolio.total_value * max_position_size) / price))
        return max(0, min(quantity, max_by_cash, max_by_position))

    @staticmethod
    def _proposal_to_decision(
        cycle_id: str,
        proposal: LLMTradeProposal,
        portfolio: PortfolioState,
        latest_prices: dict[str, float],
        allowed_symbols: list[str],
        *,
        max_position_size: float = 0.20,
        candles_by_symbol: dict[str, list[Candle]] | None = None,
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

        price = conservative_market_price(symbol, latest_prices, candles_by_symbol)
        if price <= 0:
            price = PositionManager.resolve_market_price(symbol, portfolio, latest_prices)
        if price <= 0:
            return TradeDecision(
                cycle_id=cycle_id,
                symbol=symbol,
                action=TradeAction.HOLD,
                reason=f"No price for {symbol}",
            )

        if action in {TradeAction.BUY, TradeAction.ADD}:
            if quantity <= 0:
                return TradeDecision(cycle_id=cycle_id, action=TradeAction.HOLD, reason="LLM BUY without quantity")
            capped = LLMTradingAdvisor._cap_buy_quantity(
                quantity, price, portfolio, max_position_size=max_position_size
            )
            if capped <= 0:
                return TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason=f"LLM BUY {symbol} capped to 0 (cash/position limits)",
                )
            if capped < quantity:
                quantity = capped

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
