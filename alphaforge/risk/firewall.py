from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioState, RiskConstitution, RiskMode, RiskReport, TradeAction, TradeDecision, TurnoverState
from alphaforge.portfolio.what_if import WhatIfPortfolioSimulator


class RiskFirewall:
    def __init__(self, constitution: RiskConstitution) -> None:
        self.constitution = constitution
        self.what_if = WhatIfPortfolioSimulator()

    def validate(
        self,
        decision: TradeDecision,
        portfolio: PortfolioState,
        opportunity: Opportunity | None = None,
        daily_drawdown: float = 0.0,
        stale_data: bool = False,
        turnover_state: TurnoverState | None = None,
    ) -> RiskReport:
        checks: dict[str, str] = {}
        reasons: list[str] = []
        risk_mode = RiskMode.NORMAL

        if decision.action in {TradeAction.HOLD, TradeAction.REJECT}:
            return RiskReport(approved=False, risk_score=50, checks={"action": "NO_TRADE"}, reasons=[decision.reason or "No trade action"])

        is_exit = decision.action in {TradeAction.SELL, TradeAction.REDUCE, TradeAction.CLOSE, TradeAction.TAKE_PROFIT}

        if stale_data and self.constitution.block_stale_data and not is_exit:
            checks["stale_data"] = "FAIL"
            reasons.append("Рыночные данные устарели")
        else:
            checks["stale_data"] = "PASS"

        if portfolio.cash < 0:
            checks["cash"] = "FAIL"
            reasons.append("Отрицательный cash в портфеле")
        else:
            checks["cash"] = "PASS"

        if daily_drawdown <= -self.constitution.max_daily_drawdown:
            checks["daily_drawdown"] = "FAIL" if not is_exit else "PASS"
            if not is_exit:
                reasons.append("Дневная просадка превышает лимит")
                risk_mode = RiskMode.LOCKDOWN
            else:
                reasons.append("Дневная просадка высокая: разрешён только выход из позиций")
                risk_mode = RiskMode.DEFENSE
        elif daily_drawdown <= -self.constitution.max_daily_drawdown * 0.6:
            checks["daily_drawdown"] = "WARN"
            reasons.append("Дневная просадка близка к лимиту")
            risk_mode = RiskMode.DEFENSE
        else:
            checks["daily_drawdown"] = "PASS"

        if opportunity is not None and not is_exit:
            checks["opportunity_blocked"] = "FAIL" if opportunity.blocked else "PASS"
            if opportunity.blocked:
                reasons.append("Opportunity заблокирована upstream-фильтрами")
            if opportunity.risk_reward < self.constitution.min_reward_risk:
                checks["risk_reward"] = "FAIL"
                reasons.append("Risk/reward ниже Risk Constitution")
            else:
                checks["risk_reward"] = "PASS"
            if self.constitution.block_low_liquidity and opportunity.capital_preservation_score < 28:
                checks["capital_preservation"] = "FAIL"
                reasons.append("Низкая capital preservation score")
            else:
                checks["capital_preservation"] = "PASS"
        elif is_exit:
            checks["opportunity"] = "SKIPPED_EXIT"
        else:
            checks["opportunity"] = "UNKNOWN"

        if self.constitution.require_stop_loss and decision.action in {TradeAction.BUY, TradeAction.ADD}:
            # Stop may be unavailable at order layer, but must exist in upstream signals/thesis in full mode.
            checks["stop_loss_required"] = "WARN"
            reasons.append("Stop-loss должен быть задан Position Manager / Smart Exit после входа")

        what_if = self.what_if.simulate(
            portfolio=portfolio,
            decision=decision,
            max_total_exposure=self.constitution.max_total_exposure,
            max_position_size=self.constitution.max_position_size,
        )
        checks["what_if"] = "PASS" if what_if.approved else "FAIL"
        reasons.extend(what_if.reasons)

        hard_fail = any(value == "FAIL" for value in checks.values())
        approved = not hard_fail and (is_exit or risk_mode != RiskMode.LOCKDOWN)
        risk_score = 20.0
        risk_score += 25.0 if not what_if.approved else 0.0
        risk_score += 20.0 if checks.get("daily_drawdown") == "WARN" else 0.0
        risk_score += 35.0 if hard_fail else 0.0
        if turnover_state and turnover_state.progress < 0.25:
            checks["turnover_progress"] = "WATCH"
        return RiskReport(
            approved=approved,
            risk_score=min(100.0, risk_score),
            checks=checks,
            reasons=reasons,
            risk_mode=risk_mode,
        )
