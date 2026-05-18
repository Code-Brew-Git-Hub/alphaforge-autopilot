# Strategies (Role 2)

Стратегии и Strategy Council для Portfolio Brain.

## Модули

| Файл | Назначение |
|------|------------|
| `base.py` | BaseStrategy |
| `momentum.py` | Momentum |
| `breakout.py` | Breakout |
| `trend_pullback.py` | Trend Pullback |
| `mean_reversion.py` | Mean Reversion |
| `defensive_exit.py` | Defensive Exit (portfolio-aware) |
| `council.py` | Strategy Council |
| `arena.py` / `strategy_arena.py` | Strategy Arena |
| `quarantine.py` / `strategy_quarantine.py` | Strategy Quarantine |
| `health.py` | Strategy Health Score |
| `confidence.py` | Confidence calibration |

## Правила

- Объяснимые `StrategySignal` и `CouncilDecision` (confidence, conflict, reason).
- Council не одобряет BUY при `conflict_level=HIGH` или blocked opportunity.
