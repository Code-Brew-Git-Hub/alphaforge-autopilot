# Opportunities (MOEX market data)

Поиск и ранжирование возможностей: Alpha Score, preservation, guards, thesis.

## Модули

| Файл | Назначение |
|------|------------|
| `radar.py` | Opportunity Radar (orchestrator) |
| `ranking.py` | Top-N ranking |
| `alpha_score.py` | Alpha Score 0..100 |
| `capital_preservation.py` | Capital Preservation Score |
| `guards.py` | FOMO, late entry, false breakout, liquidity trap |
| `scenario_simulator.py` | Expected return / R:R |
| `trade_thesis.py` | Trade Thesis builder |

## Правила

- Каждая opportunity: score, reasons, risk_flags, thesis.
- Мусорные входы → `blocked=True` или `REJECT`.
- Совместимость только через `core/schemas.py`.
