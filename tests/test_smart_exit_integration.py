from alphaforge.core.schemas import Opportunity, PortfolioState, Position, TradeAction
from alphaforge.core.schemas import TradeDecision
from alphaforge.portfolio.brain import PortfolioBrain
from alphaforge.risk.firewall import RiskFirewall
from alphaforge.core.schemas import RiskConstitution


def test_portfolio_brain_plans_close_on_stop_loss():
    portfolio = PortfolioState(
        cash=500_000,
        total_value=1_000_000,
        positions=[
            Position(symbol="SBER", quantity=100, avg_price=300.0, market_price=290.0, pnl=-1000.0),
        ],
    )
    plan = PortfolioBrain(stop_loss_pct=-0.025).plan(
        "c1",
        portfolio,
        [],
        {"SBER": 290.0},
    )
    exits = [a for a in plan.actions if a.action == TradeAction.CLOSE]
    assert len(exits) == 1
    assert exits[0].symbol == "SBER"
    assert exits[0].quantity_delta == -100


def test_risk_firewall_allows_exit_when_opportunity_blocked():
    portfolio = PortfolioState(cash=100, total_value=1000, positions=[])
    blocked = Opportunity(
        symbol="SBER",
        action_candidate=TradeAction.HOLD,
        alpha_score=10,
        capital_preservation_score=10,
        risk_reward=0.5,
        blocked=True,
    )
    decision = TradeDecision(
        cycle_id="c1",
        symbol="SBER",
        action=TradeAction.CLOSE,
        quantity=5,
        price=100.0,
        reason="Smart Exit: stop-loss condition",
    )
    report = RiskFirewall(RiskConstitution()).validate(
        decision=decision,
        portfolio=portfolio,
        opportunity=blocked,
        daily_drawdown=-0.04,
    )
    assert report.approved


def test_portfolio_brain_plans_take_profit_on_gain():
    portfolio = PortfolioState(
        cash=500_000,
        total_value=1_000_000,
        positions=[
            Position(symbol="GAZP", quantity=100, avg_price=100.0, market_price=105.0, pnl=500.0),
        ],
    )
    plan = PortfolioBrain(take_profit_pct=0.04).plan("c1", portfolio, [], {"GAZP": 105.0})
    tp = [a for a in plan.actions if a.action == TradeAction.TAKE_PROFIT]
    assert len(tp) == 1
    assert tp[0].symbol == "GAZP"
    assert tp[0].quantity_delta == -35
