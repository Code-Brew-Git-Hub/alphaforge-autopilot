from __future__ import annotations

from alphaforge.core.schemas import Opportunity, PortfolioPlan, PortfolioState, Position, RiskMode, TradeAction, TradeDecision
from alphaforge.portfolio.allocator import AdaptiveCapitalAllocator
from alphaforge.portfolio.heat_meter import PortfolioHeatMeter
from alphaforge.portfolio.opportunity_rotation import OpportunityRotation
from alphaforge.portfolio.rebalancer import RebalancingEngine
from alphaforge.risk.profit_lock import ProfitLockEngine
from alphaforge.risk.smart_exit import SmartExitEngine


class PortfolioBrain:
    def __init__(
        self,
        allocator: AdaptiveCapitalAllocator | None = None,
        *,
        stop_loss_pct: float = -0.025,
        take_profit_pct: float = 0.04,
        take_profit_fraction: float = 0.35,
    ) -> None:
        self.allocator = allocator or AdaptiveCapitalAllocator()
        self.heat_meter = PortfolioHeatMeter()
        self.rotation = OpportunityRotation()
        self.rebalancer = RebalancingEngine()
        self.smart_exit = SmartExitEngine()
        self.profit_lock = ProfitLockEngine()
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.take_profit_fraction = take_profit_fraction

    @staticmethod
    def _position_with_live_price(position: Position, latest_prices: dict[str, float]) -> Position:
        market = float(latest_prices.get(position.symbol) or position.market_price or position.avg_price)
        if market <= 0:
            market = position.avg_price
        pnl = round((market - position.avg_price) * position.quantity, 2) if position.avg_price > 0 else 0.0
        return position.model_copy(update={"market_price": market, "pnl": pnl})

    def plan(
        self,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: list[Opportunity],
        latest_prices: dict[str, float],
        max_position_size: float = 0.20,
        risk_mode: RiskMode | None = None,
    ) -> PortfolioPlan:
        heat = self.heat_meter.calculate(portfolio)
        active_mode = risk_mode or heat.mode
        actions: list = []
        for position in portfolio.positions:
            if position.quantity <= 0:
                continue
            live = self._position_with_live_price(position, latest_prices)
            exit_action = self.smart_exit.evaluate(live, stop_loss_pct=self.stop_loss_pct)
            if exit_action is not None:
                actions.append(exit_action)
                continue
            profit_action = self.profit_lock.evaluate_position(
                live,
                take_partial_profit_pct=self.take_profit_pct,
                sell_fraction=self.take_profit_fraction,
            )
            if profit_action is not None:
                actions.append(profit_action)
        actions.extend(self.rebalancer.suggest_reductions(portfolio, max_position_size=max_position_size))
        notes = self.rotation.rotation_notes(portfolio, opportunities)
        selected_symbol = None
        for opportunity in opportunities:
            if opportunity.blocked or opportunity.action_candidate not in {TradeAction.BUY, TradeAction.ADD}:
                continue
            price = latest_prices.get(opportunity.symbol, 0.0)
            action = self.allocator.build_action(portfolio, opportunity, price, active_mode)
            if action.action != TradeAction.REJECT:
                actions.append(action)
                selected_symbol = opportunity.symbol
                break
        if selected_symbol is None:
            notes.append("Portfolio Brain не нашёл сделку, проходящую базовые условия")
        projected_cash = portfolio.cash - sum(a.estimated_value for a in actions if a.action in {TradeAction.BUY, TradeAction.ADD})
        return PortfolioPlan(
            cycle_id=cycle_id,
            actions=actions,
            selected_symbol=selected_symbol,
            risk_mode=active_mode,
            projected_cash=round(projected_cash, 2),
            notes=notes,
        )

    def to_trade_decision(self, plan: PortfolioPlan, price_by_symbol: dict[str, float]) -> TradeDecision:
        buy_action = next((a for a in plan.actions if a.action in {TradeAction.BUY, TradeAction.ADD} and a.quantity_delta > 0), None)
        if not buy_action:
            return TradeDecision(cycle_id=plan.cycle_id, action=TradeAction.HOLD, reason="Portfolio plan has no buy action")
        return TradeDecision(
            cycle_id=plan.cycle_id,
            symbol=buy_action.symbol,
            action=TradeAction.BUY,
            quantity=buy_action.quantity_delta,
            price=price_by_symbol.get(buy_action.symbol, buy_action.estimated_price),
            reason=buy_action.reason,
        )
