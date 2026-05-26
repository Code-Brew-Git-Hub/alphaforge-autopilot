from alphaforge.core.schemas import Opportunity, PortfolioState, Position, TradeAction
from alphaforge.portfolio.opportunity_rotation import OpportunityRotation


def test_rotation_suggests_close_on_weak_loser():
    portfolio = PortfolioState(
        cash=100_000,
        total_value=1_000_000,
        positions=[
            Position(symbol="GAZP", quantity=50, avg_price=200.0, market_price=190.0, pnl=-500),
        ],
    )
    opportunities = [
        Opportunity(
            symbol="SBER",
            action_candidate=TradeAction.BUY,
            alpha_score=85,
            capital_preservation_score=70,
            risk_reward=2.0,
        ),
    ]
    actions = OpportunityRotation().suggest_rotation_actions(
        portfolio, opportunities, {"GAZP": 190.0, "SBER": 250.0}
    )
    assert len(actions) == 1
    assert actions[0].symbol == "GAZP"
    assert actions[0].action == TradeAction.CLOSE
