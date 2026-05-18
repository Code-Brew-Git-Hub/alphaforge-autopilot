from __future__ import annotations

from typing import Dict, List

from alphaforge.core.schemas import FeatureSet, MarketRegime, Opportunity, TradeAction
from alphaforge.market.asset_playbooks import AssetPlaybooks
from alphaforge.market.regime_playbooks import RegimePlaybooks
from alphaforge.market.session_state import SessionState
from alphaforge.opportunities.alpha_score import AlphaScore
from alphaforge.opportunities.capital_preservation import CapitalPreservationScore
from alphaforge.opportunities.guards import OpportunityGuards
from alphaforge.opportunities.scenario_simulator import ScenarioSimulator
from alphaforge.opportunities.trade_thesis import TradeThesisBuilder


class OpportunityRadar:
    """Scan features and emit ranked opportunities with thesis and risk flags."""

    def __init__(self, sector_by_symbol: Dict[str, str]) -> None:
        self._playbooks = AssetPlaybooks(sector_by_symbol)
        self._alpha = AlphaScore()
        self._preservation = CapitalPreservationScore()
        self._guards = OpportunityGuards()
        self._simulator = ScenarioSimulator()
        self._thesis = TradeThesisBuilder()

    def scan(
        self,
        features: List[FeatureSet],
        regimes: Dict[str, MarketRegime],
        session: SessionState,
        min_alpha: float = 62.0,
        min_preservation: float = 35.0,
    ) -> List[Opportunity]:
        opportunities: List[Opportunity] = []
        for fs in features:
            regime = regimes.get(fs.symbol, MarketRegime(name=fs.regime, confidence=0.5))
            sector = self._playbooks.sector_for(fs.symbol)
            playbook_ok, playbook_reason = self._playbooks.passes_playbook(fs, sector)
            guard = self._guards.evaluate(fs)
            alpha = self._alpha.compute(fs)
            preservation = self._preservation.compute(fs)
            expected_return = self._simulator.expected_return(fs)
            risk_reward = self._simulator.risk_reward(fs, expected_return)

            reasons = [
                f"momentum={fs.momentum_score:.2f}",
                f"trend={fs.trend_score:.2f}",
                f"regime={fs.regime}",
                playbook_reason,
            ]
            risk_flags = list(guard.flags)
            if not playbook_ok:
                risk_flags.append(f"playbook_reject: {playbook_reason}")

            blocked = guard.blocked or not playbook_ok or preservation < min_preservation
            regime_action = RegimePlaybooks.allowed_action(regime)
            if regime_action in {TradeAction.REJECT, TradeAction.HOLD}:
                blocked = True
                risk_flags.append(f"regime_blocks_entry: {regime.name}")
            if not session.allow_new_entries:
                blocked = True
                risk_flags.append(f"session_blocks_entry: {session.phase.value}")

            action = TradeAction.BUY if alpha >= min_alpha and not blocked else TradeAction.HOLD
            if alpha < min_alpha:
                risk_flags.append(f"alpha_below_threshold: {alpha:.1f} < {min_alpha}")

            thesis = self._thesis.build(fs, regime, reasons)
            opportunities.append(
                Opportunity(
                    symbol=fs.symbol,
                    action_candidate=action,
                    alpha_score=alpha,
                    capital_preservation_score=preservation,
                    expected_return=expected_return,
                    risk_reward=risk_reward,
                    thesis=thesis,
                    reasons=reasons,
                    risk_flags=risk_flags,
                    blocked=blocked,
                )
            )
        return opportunities
