from alphaforge.core.schemas import Opportunity, PortfolioState, RiskConstitution, TradeAction, TradeDecision
from alphaforge.risk.firewall import RiskFirewall


def test_risk_firewall_blocks_oversized_position():
    firewall = RiskFirewall(RiskConstitution(max_position_size=0.20, max_total_exposure=0.85, min_reward_risk=1.5))
    portfolio = PortfolioState(cash=100_000, total_value=100_000, positions=[])
    decision = TradeDecision(cycle_id="c1", symbol="SBER", action=TradeAction.BUY, quantity=5000, price=100)
    opportunity = Opportunity(symbol="SBER", action_candidate=TradeAction.BUY, alpha_score=80, capital_preservation_score=80, risk_reward=2.0)
    report = firewall.validate(decision, portfolio, opportunity)
    assert not report.approved
    assert report.checks["what_if"] == "FAIL"


def test_risk_firewall_approves_valid_trade_with_stop_warning():
    firewall = RiskFirewall(RiskConstitution(max_position_size=0.20, max_total_exposure=0.85, min_reward_risk=1.5))
    portfolio = PortfolioState(cash=100_000, total_value=100_000, positions=[])
    decision = TradeDecision(cycle_id="c1", symbol="SBER", action=TradeAction.BUY, quantity=100, price=100)
    opportunity = Opportunity(symbol="SBER", action_candidate=TradeAction.BUY, alpha_score=80, capital_preservation_score=80, risk_reward=2.0)
    report = firewall.validate(decision, portfolio, opportunity)
    assert report.approved
    assert report.checks["risk_reward"] == "PASS"
    assert report.checks["stop_loss_required"] == "WARN"
