from __future__ import annotations

from moex_market.models import (
  Opportunity,
  MarketRunInput,
  StrategyAssignment,
  StrategyId,
)


class StrategyEngine:
  """Map opportunities to executable strategy assignments."""

  def build_plan(
    self,
    opportunities: list[Opportunity],
    role_input: MarketRunInput,
  ) -> list[StrategyAssignment]:
    if not opportunities:
      return []

    preferred = set(role_input.preferred_strategies)
    total_score = sum(o.score for o in opportunities) or 1.0
    assignments: list[StrategyAssignment] = []

    for opp in opportunities:
      strategy_id = opp.strategy_hint
      if preferred and strategy_id not in preferred and StrategyId.HOLD not in preferred:
        # fallback to first preferred strategy with reduced confidence
        strategy_id = next(iter(preferred))
        confidence = opp.score * 0.65
      else:
        confidence = opp.score

      weight = (opp.score / total_score) * role_input.risk_budget
      params = self._default_params(strategy_id, opp)

      assignments.append(
        StrategyAssignment(
          secid=opp.secid,
          strategy_id=strategy_id,
          side=opp.side,
          weight=round(min(1.0, weight), 4),
          confidence=round(confidence, 4),
          params=params,
          notes=opp.rationale,
        )
      )

    # Normalize weights to sum <= 1
    weight_sum = sum(a.weight for a in assignments) or 1.0
    if weight_sum > 1.0:
      for a in assignments:
        a.weight = round(a.weight / weight_sum, 4)

    return assignments

  @staticmethod
  def _default_params(strategy_id: StrategyId, opp: Opportunity) -> dict[str, float | int | str]:
    base = {
      "stop_loss_pct": opp.stop_loss_pct or 3.0,
      "take_profit_pct": opp.take_profit_pct or 5.0,
    }
    if strategy_id == StrategyId.MOMENTUM:
      base.update({"lookback": 20, "entry_mode": "trend_follow"})
    elif strategy_id == StrategyId.MEAN_REVERSION:
      base.update({"lookback": 14, "z_entry": 1.5})
    elif strategy_id == StrategyId.BREAKOUT:
      base.update({"lookback": 10, "breakout_buffer_pct": 0.4})
    elif strategy_id == StrategyId.HOLD:
      base.update({"lookback": 5})
    return base
