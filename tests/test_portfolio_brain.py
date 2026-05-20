from alphaforge.core.schemas import Opportunity, PortfolioState, TradeAction
from alphaforge.portfolio.brain import PortfolioBrain


def test_portfolio_brain_builds_buy_plan_for_good_opportunity():
    portfolio = PortfolioState(cash=1_000_000, total_value=1_000_000, positions=[])
    opportunity = Opportunity(symbol="SBER", action_candidate=TradeAction.BUY, alpha_score=85, capital_preservation_score=80, risk_reward=2.0)
    plan = PortfolioBrain().plan("c1", portfolio, [opportunity], {"SBER": 100.0})
    assert plan.selected_symbol == "SBER"
    assert plan.actions
    decision = PortfolioBrain().to_trade_decision(plan, {"SBER": 100.0})
    assert decision.action == TradeAction.BUY
    assert decision.quantity > 0
