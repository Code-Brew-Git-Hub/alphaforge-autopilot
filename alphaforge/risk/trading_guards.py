from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.competition.leaderboard_strategy import LeaderboardStrategy
from alphaforge.core.schemas import RiskConstitution, RiskMode, RiskReport, ScoringState, TradeAction, TradeDecision, TurnoverState
from alphaforge.portfolio.adaptive_risk_budget import AdaptiveRiskBudget
from alphaforge.portfolio.heat_meter import PortfolioHeat
from alphaforge.risk.drawdown_governor import DrawdownGovernor
from alphaforge.risk.emergency_captain import EmergencyCaptain
from alphaforge.risk.kill_switch import KillSwitchPolicy
from alphaforge.risk.overtrading import OvertradingGuard
from alphaforge.risk.profit_protection import ProfitProtectionMode

_RISK_STRICTNESS = {
    RiskMode.OPPORTUNITY: 0,
    RiskMode.NORMAL: 1,
    RiskMode.DEFENSE: 2,
    RiskMode.LOCKDOWN: 3,
}


def strictest_mode(*modes: RiskMode) -> RiskMode:
    return max(modes, key=lambda m: _RISK_STRICTNESS.get(m, 1))


class TradingGuards:
    """Pre-trade risk gates: kill switch, overtrading, emergency, drawdown, competition mode."""

    def __init__(self, constitution: RiskConstitution) -> None:
        self.constitution = constitution
        self.kill_switch = KillSwitchPolicy()
        self.overtrading = OvertradingGuard(
            max_trades_per_day=constitution.max_trades_per_day,
            max_trades_per_hour=max(5, constitution.max_trades_per_day // 4),
        )
        self.emergency = EmergencyCaptain()
        self.profit_protection = ProfitProtectionMode()
        self.drawdown_governor = DrawdownGovernor()
        self.adaptive_budget = AdaptiveRiskBudget()
        self.leaderboard = LeaderboardStrategy()
        self._failed_orders_session = 0
        self._rule_violations = 0

    def record_trade(self, timestamp: datetime | None = None) -> None:
        self.overtrading.record_trade(timestamp)

    def record_failed_order(self) -> None:
        self._failed_orders_session += 1

    def set_rule_violations(self, count: int) -> None:
        self._rule_violations = max(0, int(count))

    def resolve_risk_mode(
        self,
        *,
        heat: PortfolioHeat,
        daily_drawdown: float,
        total_drawdown: float,
        turnover_state: TurnoverState,
        scoring: ScoringState,
    ) -> tuple[RiskMode, list[str]]:
        notes: list[str] = []
        daily_pnl_pct = -daily_drawdown
        modes = [
            heat.mode,
            self.adaptive_budget.choose_mode(heat, daily_drawdown=daily_drawdown, turnover_state=turnover_state),
            self.drawdown_governor.mode_for(daily_drawdown, total_drawdown),
            self.profit_protection.mode_for_daily_pnl(daily_pnl_pct),
        ]
        lb_mode, lb_reason = self.leaderboard.choose_competition_mode(scoring, turnover_state, drawdown=daily_drawdown)
        modes.append(lb_mode)
        notes.append(lb_reason)
        mode = strictest_mode(*modes)
        return mode, notes

    def check_decision(
        self,
        decision: TradeDecision,
        *,
        daily_drawdown: float,
        broker_ok: bool = True,
        data_fresh: bool = True,
        volatility_shock: bool = False,
    ) -> RiskReport:
        is_exit = decision.action in {
            TradeAction.SELL,
            TradeAction.REDUCE,
            TradeAction.CLOSE,
            TradeAction.TAKE_PROFIT,
        }
        checks: dict[str, str] = {}
        reasons: list[str] = []

        emergency = self.emergency.evaluate(
            broker_ok=broker_ok,
            data_fresh=data_fresh,
            failed_orders_count=self._failed_orders_session,
            volatility_shock=volatility_shock,
        )
        if emergency.emergency and not is_exit:
            checks["emergency"] = "FAIL"
            reasons.extend(emergency.reasons)
        else:
            checks["emergency"] = "PASS"

        stop, kill_reasons = self.kill_switch.should_stop_new_trades(
            daily_drawdown=daily_drawdown,
            failed_orders_count=self._failed_orders_session,
            rule_violations=self._rule_violations,
        )
        if stop and not is_exit:
            checks["kill_switch"] = "FAIL"
            reasons.extend(kill_reasons)
            risk_mode = RiskMode.LOCKDOWN
        else:
            checks["kill_switch"] = "PASS"
            risk_mode = RiskMode.NORMAL

        can_trade, ot_reason = self.overtrading.can_trade()
        if not can_trade and not is_exit:
            checks["overtrading"] = "FAIL"
            reasons.append(ot_reason)
        else:
            checks["overtrading"] = "PASS"

        approved = all(value == "PASS" for value in checks.values())
        return RiskReport(
            approved=approved,
            risk_score=75.0 if not approved else 15.0,
            checks=checks,
            reasons=reasons,
            risk_mode=risk_mode if not approved else RiskMode.NORMAL,
        )

    def trade_times_snapshot(self) -> list[str]:
        return [t.isoformat() for t in self.overtrading.trade_times]

    def restore_trade_times(self, items: list[str]) -> None:
        from collections import deque

        restored: deque[datetime] = deque()
        for raw in items:
            try:
                restored.append(datetime.fromisoformat(raw))
            except ValueError:
                continue
        self.overtrading.trade_times = restored
