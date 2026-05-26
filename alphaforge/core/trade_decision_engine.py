from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from alphaforge.ai.trading_advisor import LLMTradingAdvisor
from alphaforge.compliance.ai_audit_log import AIAuditLog
from alphaforge.competition.scoring_tracker import ScoringTracker
from alphaforge.competition.stage_manager import CompetitionStageManager
from alphaforge.competition.turnover_governor import TurnoverGovernor
from alphaforge.core.agent_config import AgentLoopConfig
from alphaforge.core.schemas import (
    Candle,
    CouncilDecision,
    Instrument,
    LLMResult,
    Opportunity,
    PortfolioState,
    RiskMode,
    RiskReport,
    TradeAction,
    TradeDecision,
    TurnoverState,
)
from alphaforge.execution.engine import ExecutionEngine
from alphaforge.execution.position_manager import PositionManager
from alphaforge.market.algopack_feed import fetch_algopack_for_symbols
from alphaforge.market.session_state import TradingSessionStateMachine
from alphaforge.portfolio.brain import PortfolioBrain
from alphaforge.risk.firewall import RiskFirewall
from alphaforge.risk.trading_guards import TradingGuards
from alphaforge.ai.provider_router import LLMProviderRouter

logger = logging.getLogger(__name__)


class TradeDecisionEngine:
    """Portfolio brain + LLM + algorithmic fallback for a single cycle trade decision."""

    def __init__(
        self,
        *,
        portfolio_brain: PortfolioBrain,
        risk_firewall: RiskFirewall,
        trading_advisor: LLMTradingAdvisor,
        llm_router: LLMProviderRouter,
        llm_controls_trading: bool,
        ai_audit: AIAuditLog,
        config: AgentLoopConfig,
        execution: ExecutionEngine,
        turnover_governor: TurnoverGovernor,
        stage_manager: CompetitionStageManager,
        trading_guards: TradingGuards,
        scoring_tracker: ScoringTracker,
        universe_symbols: list[str] | None = None,
        instruments: list[Instrument] | None = None,
    ) -> None:
        self.portfolio_brain = portfolio_brain
        self.risk_firewall = risk_firewall
        self.trading_advisor = trading_advisor
        self.llm_router = llm_router
        self.llm_controls_trading = llm_controls_trading
        self.ai_audit = ai_audit
        self.config = config
        self.execution = execution
        self.turnover_governor = turnover_governor
        self.stage_manager = stage_manager
        self.trading_guards = trading_guards
        self.scoring_tracker = scoring_tracker
        self.universe_symbols = universe_symbols
        self.instruments = instruments or []
        self._session_sm = TradingSessionStateMachine()

    def _session_blocks_new_entries(self, as_of: datetime | None) -> tuple[bool, str]:
        session = self._session_sm.evaluate(as_of)
        if session.allow_new_entries:
            return False, ""
        return True, session.reason

    def allowed_symbols(
        self,
        opportunities: List[Opportunity],
        latest_prices: Dict[str, float],
    ) -> List[str]:
        if self.universe_symbols:
            return sorted(self.universe_symbols)
        symbols = {o.symbol for o in opportunities}
        symbols.update(latest_prices.keys())
        return sorted(symbols)

    @staticmethod
    def algopack_symbols(
        opportunities: List[Opportunity],
        portfolio: PortfolioState,
        *,
        max_symbols: int = 12,
    ) -> List[str]:
        symbols: set[str] = set()
        for opp in opportunities[:8]:
            if opp.symbol:
                symbols.add(opp.symbol)
        for pos in portfolio.positions:
            if pos.symbol:
                symbols.add(pos.symbol)
        return sorted(symbols)[:max_symbols]

    def _merge_guard_veto(
        self,
        decision: TradeDecision,
        risk: RiskReport,
        guard: RiskReport,
    ) -> tuple[TradeDecision, RiskReport]:
        if guard.approved:
            return decision, risk
        merged_checks = {**risk.checks, **guard.checks}
        merged_reasons = list(risk.reasons) + list(guard.reasons)
        veto_risk = risk.model_copy(
            update={
                "approved": False,
                "checks": merged_checks,
                "reasons": merged_reasons,
                "risk_mode": guard.risk_mode,
            }
        )
        return (
            TradeDecision(
                cycle_id=decision.cycle_id,
                action=TradeAction.HOLD,
                symbol=decision.symbol,
                reason=f"Trading guards: {'; '.join(guard.reasons)}",
                risk_report=veto_risk,
            ),
            veto_risk,
        )

    def decide(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        council_decisions: List[CouncilDecision],
        latest_prices: Dict[str, float],
        daily_drawdown: float,
        total_drawdown: float = 0.0,
        turnover_state: TurnoverState,
        as_of: datetime | None = None,
        volatility_shock: bool = False,
        data_fresh: bool = True,
        broker_ok: bool = True,
        candles_by_symbol: Dict[str, List[Candle]] | None = None,
    ) -> tuple[TradeDecision, RiskReport, Optional[LLMResult]]:
        if self.execution.safe_mode_remaining_cycles > 0:
            risk = RiskReport(
                approved=False,
                checks={"execution": "SAFE_MODE"},
                reasons=["execution_safe_mode"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason="execution_safe_mode",
                    risk_report=risk,
                ),
                risk,
                None,
            )

        heat = self.portfolio_brain.heat_meter.calculate(portfolio, daily_drawdown=daily_drawdown)
        scoring = self.scoring_tracker.estimate(portfolio)
        effective_risk, risk_notes = self.trading_guards.resolve_risk_mode(
            heat=heat,
            daily_drawdown=daily_drawdown,
            total_drawdown=total_drawdown,
            turnover_state=turnover_state,
            scoring=scoring,
        )
        hint_mode, hint_reason = self.turnover_governor.mode_hint(
            days_left=self.stage_manager.days_left(),
            portfolio_heat=heat.heat_score,
            daily_drawdown=daily_drawdown,
        )
        if effective_risk not in {RiskMode.LOCKDOWN, RiskMode.DEFENSE} and hint_mode == RiskMode.OPPORTUNITY:
            effective_risk = hint_mode

        plan = self.portfolio_brain.plan(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=latest_prices,
            max_position_size=self.config.max_position_size,
            risk_mode=effective_risk,
            daily_drawdown=daily_drawdown,
            instruments=self.instruments,
            council_decisions=council_decisions,
        )
        plan_notes = list(risk_notes) + plan.notes[:4]
        exit_decision, exit_risk = self._trade_from_plan_exits(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=latest_prices,
            plan=plan,
            daily_drawdown=daily_drawdown,
            turnover_state=turnover_state,
            volatility_shock=volatility_shock,
            data_fresh=data_fresh,
            broker_ok=broker_ok,
        )
        if exit_decision is not None and exit_risk is not None:
            return exit_decision, exit_risk, None

        buy_hint = self.portfolio_brain.to_trade_decision(plan, latest_prices)
        algorithm_hint = {
            "risk_mode": str(effective_risk),
            "selected_symbol": plan.selected_symbol,
            "notes": plan_notes[:8],
            "portfolio_brain_buy": (
                {
                    "symbol": buy_hint.symbol,
                    "action": str(buy_hint.action),
                    "quantity": buy_hint.quantity,
                    "reason": buy_hint.reason,
                }
                if buy_hint.action in {TradeAction.BUY, TradeAction.ADD} and buy_hint.symbol
                else None
            ),
            "reduce_symbols": [
                a.symbol
                for a in plan.actions
                if a.quantity_delta < 0 and a.action in {TradeAction.REDUCE, TradeAction.SELL, TradeAction.CLOSE}
            ],
        }

        if self.llm_router.enabled and self.llm_controls_trading:
            algopack_metrics = fetch_algopack_for_symbols(
                self.algopack_symbols(opportunities, portfolio),
            )
            llm_decision, llm_result = self.trading_advisor.decide(
                cycle_id=cycle_id,
                portfolio=portfolio,
                opportunities=opportunities,
                council_decisions=council_decisions,
                latest_prices=latest_prices,
                allowed_symbols=self.allowed_symbols(opportunities, latest_prices),
                risk_mode=effective_risk,
                daily_drawdown=daily_drawdown,
                portfolio_heat=heat.heat_score,
                turnover_state=turnover_state,
                algorithm_hint=algorithm_hint,
                algopack_by_symbol=algopack_metrics,
                max_position_size=self.config.max_position_size,
                candles_by_symbol=candles_by_symbol,
            )
            self.ai_audit.record(llm_result, prompt_summary="trading_decision")
            if llm_decision is not None:
                if llm_decision.action in {TradeAction.HOLD, TradeAction.REJECT}:
                    risk = RiskReport(
                        approved=False,
                        checks={"llm": "HOLD"},
                        reasons=[llm_decision.reason or "LLM hold"],
                        risk_mode=effective_risk,
                    )
                    llm_decision = llm_decision.model_copy(update={"risk_report": risk})
                    return llm_decision, risk, llm_result
                selected_opp = next((o for o in opportunities if o.symbol == llm_decision.symbol), None)
                risk = self.risk_firewall.validate(
                    decision=llm_decision,
                    portfolio=portfolio,
                    opportunity=selected_opp,
                    daily_drawdown=daily_drawdown,
                    turnover_state=turnover_state,
                )
                llm_decision = llm_decision.model_copy(update={"risk_report": risk})
                if not risk.approved:
                    veto = TradeDecision(
                        cycle_id=cycle_id,
                        action=TradeAction.HOLD,
                        symbol=llm_decision.symbol,
                        reason=f"Risk veto after LLM: {'; '.join(risk.reasons)}",
                        risk_report=risk,
                    )
                    return veto, risk, llm_result
                guard = self.trading_guards.check_decision(
                    llm_decision,
                    daily_drawdown=daily_drawdown,
                    broker_ok=broker_ok,
                    data_fresh=data_fresh,
                    volatility_shock=volatility_shock,
                )
                llm_decision, risk = self._merge_guard_veto(llm_decision, risk, guard)
                return llm_decision, risk, llm_result
            reason = llm_result.error or (llm_result.metadata or {}).get("reason") or "invalid or empty LLM response"
            logger.warning(
                "LLM trading decision unavailable, using algorithmic fallback: %s (provider=%s fallback_used=%s)",
                reason,
                llm_result.provider,
                llm_result.fallback_used,
            )

        return (
            *self._decide_algorithmic(
                cycle_id=cycle_id,
                portfolio=portfolio,
                opportunities=opportunities,
                latest_prices=latest_prices,
                plan=plan,
                effective_risk=effective_risk,
                daily_drawdown=daily_drawdown,
                total_drawdown=total_drawdown,
                turnover_state=turnover_state,
                as_of=as_of,
                volatility_shock=volatility_shock,
                data_fresh=data_fresh,
                broker_ok=broker_ok,
            ),
            None,
        )

    def _trade_from_plan_exits(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        latest_prices: Dict[str, float],
        plan: Any,
        daily_drawdown: float,
        turnover_state: TurnoverState,
        volatility_shock: bool = False,
        data_fresh: bool = True,
        broker_ok: bool = True,
    ) -> tuple[TradeDecision | None, RiskReport | None]:
        for action in plan.actions:
            if action.action not in {TradeAction.REDUCE, TradeAction.SELL, TradeAction.CLOSE, TradeAction.TAKE_PROFIT}:
                continue
            if action.quantity_delta >= 0:
                continue
            qty = abs(int(action.quantity_delta))
            if qty <= 0:
                continue
            price = float(latest_prices.get(action.symbol) or action.estimated_price or 0.0)
            if price <= 0:
                price = PositionManager.resolve_market_price(action.symbol, portfolio, latest_prices)
            if price <= 0:
                continue
            td = TradeDecision(
                cycle_id=cycle_id,
                symbol=action.symbol,
                action=action.action,
                quantity=qty,
                price=price or None,
                reason=action.reason or "portfolio rebalancing reduce",
            )
            opp = next((o for o in opportunities if o.symbol == action.symbol), None)
            risk = self.risk_firewall.validate(
                decision=td,
                portfolio=portfolio,
                opportunity=opp,
                daily_drawdown=daily_drawdown,
                turnover_state=turnover_state,
            )
            td = td.model_copy(update={"risk_report": risk})
            if not risk.approved:
                continue
            guard = self.trading_guards.check_decision(
                td,
                daily_drawdown=daily_drawdown,
                broker_ok=broker_ok,
                data_fresh=data_fresh,
                volatility_shock=volatility_shock,
            )
            if guard.approved:
                return td, risk
        return None, None

    def _decide_algorithmic(
        self,
        *,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        latest_prices: Dict[str, float],
        plan: Any,
        effective_risk: RiskMode,
        daily_drawdown: float,
        total_drawdown: float,
        turnover_state: TurnoverState,
        as_of: datetime | None = None,
        volatility_shock: bool = False,
        data_fresh: bool = True,
        broker_ok: bool = True,
    ) -> tuple[TradeDecision, RiskReport]:
        exit_decision, exit_risk = self._trade_from_plan_exits(
            cycle_id=cycle_id,
            portfolio=portfolio,
            opportunities=opportunities,
            latest_prices=latest_prices,
            plan=plan,
            daily_drawdown=daily_drawdown,
            turnover_state=turnover_state,
            volatility_shock=volatility_shock,
            data_fresh=data_fresh,
            broker_ok=broker_ok,
        )
        if exit_decision is not None and exit_risk is not None:
            return exit_decision, exit_risk

        buy_td = self.portfolio_brain.to_trade_decision(plan, latest_prices)
        session_closed, session_reason = self._session_blocks_new_entries(as_of)
        if (
            buy_td.action in {TradeAction.BUY, TradeAction.ADD}
            and buy_td.symbol
            and buy_td.quantity > 0
            and not session_closed
        ):
            selected_opp = next((o for o in opportunities if o.symbol == buy_td.symbol), None)
            risk = self.risk_firewall.validate(
                decision=buy_td,
                portfolio=portfolio,
                opportunity=selected_opp,
                daily_drawdown=daily_drawdown,
                turnover_state=turnover_state,
            )
            buy_td.risk_report = risk
            if risk.approved:
                guard = self.trading_guards.check_decision(
                    buy_td,
                    daily_drawdown=daily_drawdown,
                    broker_ok=broker_ok,
                    data_fresh=data_fresh,
                    volatility_shock=volatility_shock,
                )
                return self._merge_guard_veto(buy_td, risk, guard)
            return buy_td, risk

        if session_closed:
            risk = RiskReport(
                approved=False,
                checks={"session": "CLOSED"},
                reasons=[f"Биржа закрыта ({session_reason}): новые входы запрещены"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason=f"Биржа закрыта ({session_reason})",
                    risk_report=risk,
                ),
                risk,
            )

        return self._plan_and_check(
            portfolio,
            opportunities,
            cycle_id,
            latest_prices,
            daily_drawdown=daily_drawdown,
            turnover_state=turnover_state,
            as_of=as_of,
        )

    def _plan_and_check(
        self,
        portfolio: PortfolioState,
        opportunities: List[Opportunity],
        cycle_id: str,
        latest_prices: Dict[str, float],
        *,
        daily_drawdown: float,
        turnover_state: TurnoverState,
        as_of: datetime | None = None,
    ) -> tuple[TradeDecision, RiskReport]:
        session_closed, session_reason = self._session_blocks_new_entries(as_of)
        if session_closed:
            risk = RiskReport(
                approved=False,
                checks={"session": "CLOSED"},
                reasons=[f"Биржа закрыта ({session_reason}): новые входы запрещены"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason=f"Биржа закрыта ({session_reason})",
                    risk_report=risk,
                ),
                risk,
            )

        best = next((o for o in opportunities if o.action_candidate == TradeAction.BUY and not o.blocked), None)
        if best is None:
            risk = RiskReport(approved=False, checks={"opportunity": "NO_TRADE"}, reasons=["No approved opportunity"])
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason="No approved opportunity",
                    risk_report=risk,
                ),
                risk,
            )

        if self.execution.safe_mode_remaining_cycles > 0:
            risk = RiskReport(
                approved=False,
                checks={"execution": "SAFE_MODE"},
                reasons=["execution_safe_mode"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    action=TradeAction.HOLD,
                    reason="execution_safe_mode",
                    risk_report=risk,
                ),
                risk,
            )

        market_price = PositionManager.resolve_market_price(best.symbol, portfolio, latest_prices)
        if market_price <= 0:
            risk = RiskReport(
                approved=False,
                checks={"market_price": "FAIL"},
                reasons=[f"no price for {best.symbol}"],
                risk_mode=RiskMode.DEFENSE,
            )
            return (
                TradeDecision(
                    cycle_id=cycle_id,
                    symbol=best.symbol,
                    action=TradeAction.REJECT,
                    reason=f"no market price for {best.symbol}",
                    risk_report=risk,
                ),
                risk,
            )

        position_value = portfolio.total_value * self.config.base_position_fraction
        quantity = max(1, int(position_value / market_price))
        max_qty_by_position = max(
            1,
            int((portfolio.total_value * self.config.max_position_size) / market_price),
        )
        quantity = min(quantity, max_qty_by_position)

        estimated_cost = quantity * market_price
        new_position_weight = estimated_cost / portfolio.total_value if portfolio.total_value > 0 else 1.0
        exposure_after = PositionManager.exposure_fraction(portfolio) + new_position_weight

        checks = {
            "cash": "PASS" if estimated_cost <= portfolio.cash else "FAIL",
            "risk_reward": "PASS" if best.risk_reward >= self.config.min_reward_risk else "FAIL",
            "blocked": "PASS" if not best.blocked else "FAIL",
            "market_price": "PASS",
            "position_size": "PASS" if new_position_weight <= self.config.max_position_size else "FAIL",
            "total_exposure": "PASS" if exposure_after <= self.config.max_total_exposure else "FAIL",
        }
        approved = all(value == "PASS" for value in checks.values())
        reasons = [] if approved else [f"{key}={value}" for key, value in checks.items() if value != "PASS"]
        risk = RiskReport(
            approved=approved,
            risk_score=25 if approved else 75,
            checks=checks,
            reasons=reasons,
            risk_mode=RiskMode.NORMAL if approved else RiskMode.DEFENSE,
        )
        action = TradeAction.BUY if approved else TradeAction.REJECT
        decision = TradeDecision(
            cycle_id=cycle_id,
            symbol=best.symbol,
            action=action,
            quantity=quantity if approved else 0,
            price=market_price,
            reason=f"Best opportunity: {best.symbol}, alpha_score={best.alpha_score}",
            risk_report=risk,
        )
        return decision, risk
