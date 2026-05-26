from __future__ import annotations

from alphaforge.core.schemas import (
    CouncilDecision,
    Instrument,
    Opportunity,
    PortfolioPlan,
    PortfolioState,
    Position,
    RiskMode,
    TradeAction,
    TradeDecision,
)
from alphaforge.portfolio.allocator import AdaptiveCapitalAllocator
from alphaforge.portfolio.correlation_guard import CorrelationGuard
from alphaforge.portfolio.heat_meter import PortfolioHeatMeter
from alphaforge.portfolio.opportunity_rotation import OpportunityRotation
from alphaforge.portfolio.rebalancer import RebalancingEngine
from alphaforge.portfolio.state import position_map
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
        rotation_min_alpha: float = 70.0,
        max_same_sector_positions: int = 3,
    ) -> None:
        self.allocator = allocator or AdaptiveCapitalAllocator()
        self.heat_meter = PortfolioHeatMeter()
        self.rotation = OpportunityRotation()
        self.rebalancer = RebalancingEngine()
        self.correlation_guard = CorrelationGuard(max_same_sector_positions=max_same_sector_positions)
        self.smart_exit = SmartExitEngine()
        self.profit_lock = ProfitLockEngine()
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.take_profit_fraction = take_profit_fraction
        self.rotation_min_alpha = rotation_min_alpha

    @staticmethod
    def _position_with_live_price(position: Position, latest_prices: dict[str, float]) -> Position:
        market = float(latest_prices.get(position.symbol) or position.market_price or position.avg_price)
        if market <= 0:
            market = position.avg_price
        pnl = round((market - position.avg_price) * position.quantity, 2) if position.avg_price > 0 else 0.0
        return position.model_copy(update={"market_price": market, "pnl": pnl})

    def _correlation_pressure(self, portfolio: PortfolioState, instruments: list[Instrument]) -> float:
        if not instruments:
            return 0.0
        sector_by_symbol = {i.symbol: i.sector for i in instruments}
        positions = position_map(portfolio)
        if not positions:
            return 0.0
        from collections import Counter

        counts = Counter(sector_by_symbol.get(sym, "unknown") for sym in positions)
        if not counts:
            return 0.0
        max_sector = max(counts.values())
        cap = max(1, self.correlation_guard.max_same_sector_positions)
        return min(1.0, max_sector / cap)

    @staticmethod
    def _council_exit_actions(
        council_decisions: list[CouncilDecision],
        portfolio: PortfolioState,
        latest_prices: dict[str, float],
        skip_symbols: set[str],
    ) -> list:
        from alphaforge.core.schemas import PortfolioAction

        held = position_map(portfolio)
        actions: list = []
        for decision in council_decisions:
            if decision.symbol in skip_symbols:
                continue
            if decision.final_action not in {TradeAction.REDUCE, TradeAction.SELL, TradeAction.CLOSE}:
                continue
            position = held.get(decision.symbol)
            if not position or position.quantity <= 0:
                continue
            price = float(
                latest_prices.get(position.symbol) or position.market_price or position.avg_price or 0.0
            )
            if price <= 0:
                continue
            if decision.final_action == TradeAction.CLOSE:
                qty = position.quantity
                action = TradeAction.CLOSE
            else:
                qty = max(1, position.quantity // 2)
                action = TradeAction.REDUCE
            actions.append(
                PortfolioAction(
                    symbol=position.symbol,
                    action=action,
                    quantity_delta=-qty,
                    estimated_price=price,
                    estimated_value=round(qty * price, 2),
                    reason=f"Council {action}: {decision.reason[:120]}",
                )
            )
            skip_symbols.add(position.symbol)
        return actions

    def plan(
        self,
        cycle_id: str,
        portfolio: PortfolioState,
        opportunities: list[Opportunity],
        latest_prices: dict[str, float],
        max_position_size: float = 0.20,
        risk_mode: RiskMode | None = None,
        *,
        daily_drawdown: float = 0.0,
        instruments: list[Instrument] | None = None,
        council_decisions: list[CouncilDecision] | None = None,
    ) -> PortfolioPlan:
        instruments = instruments or []
        council_decisions = council_decisions or []
        correlation_pressure = self._correlation_pressure(portfolio, instruments)
        heat = self.heat_meter.calculate(
            portfolio,
            daily_drawdown=daily_drawdown,
            correlation_pressure=correlation_pressure,
        )
        active_mode = risk_mode or heat.mode
        actions: list = []
        skip_symbols: set[str] = set()

        for position in portfolio.positions:
            if position.quantity <= 0:
                continue
            live = self._position_with_live_price(position, latest_prices)
            exit_action = self.smart_exit.evaluate(live, stop_loss_pct=self.stop_loss_pct)
            if exit_action is not None:
                actions.append(exit_action)
                skip_symbols.add(position.symbol)
                continue
            profit_action = self.profit_lock.evaluate_position(
                live,
                take_partial_profit_pct=self.take_profit_pct,
                sell_fraction=self.take_profit_fraction,
            )
            if profit_action is not None:
                actions.append(profit_action)
                skip_symbols.add(position.symbol)

        actions.extend(
            self._council_exit_actions(council_decisions, portfolio, latest_prices, skip_symbols)
        )
        for action in self.rotation.suggest_rotation_actions(
            portfolio,
            opportunities,
            latest_prices,
            min_alpha=self.rotation_min_alpha,
        ):
            if action.symbol not in skip_symbols:
                actions.append(action)
                skip_symbols.add(action.symbol)

        actions.extend(self.rebalancer.suggest_reductions(portfolio, max_position_size=max_position_size))
        notes = self.rotation.rotation_notes(portfolio, opportunities)
        if correlation_pressure >= 0.85:
            notes.append(f"Высокая секторная концентрация (pressure={correlation_pressure:.2f})")

        selected_symbol = None
        if active_mode not in {RiskMode.LOCKDOWN}:
            for opportunity in opportunities:
                if opportunity.blocked or opportunity.action_candidate not in {TradeAction.BUY, TradeAction.ADD}:
                    continue
                price = latest_prices.get(opportunity.symbol, 0.0)
                if price <= 0:
                    continue
                if instruments:
                    candidate = next((i for i in instruments if i.symbol == opportunity.symbol), None)
                    if candidate is not None:
                        ok, corr_reason = self.correlation_guard.check(portfolio, candidate, instruments)
                        if not ok:
                            notes.append(corr_reason)
                            continue
                action = self.allocator.build_action(portfolio, opportunity, price, active_mode)
                if action.action != TradeAction.REJECT:
                    actions.append(action)
                    selected_symbol = opportunity.symbol
                    break

        if selected_symbol is None and active_mode != RiskMode.LOCKDOWN:
            notes.append("Portfolio Brain не нашёл сделку, проходящую базовые условия")
        elif active_mode == RiskMode.LOCKDOWN:
            notes.append("LOCKDOWN: новые покупки отключены")
        projected_cash = portfolio.cash - sum(
            a.estimated_value for a in actions if a.action in {TradeAction.BUY, TradeAction.ADD}
        )
        return PortfolioPlan(
            cycle_id=cycle_id,
            actions=actions,
            selected_symbol=selected_symbol,
            risk_mode=active_mode,
            projected_cash=round(projected_cash, 2),
            notes=notes,
        )

    def to_trade_decision(self, plan: PortfolioPlan, price_by_symbol: dict[str, float]) -> TradeDecision:
        buy_action = next(
            (a for a in plan.actions if a.action in {TradeAction.BUY, TradeAction.ADD} and a.quantity_delta > 0),
            None,
        )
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
