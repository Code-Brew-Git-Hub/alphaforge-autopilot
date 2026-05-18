# Role 2 — Market / Opportunities / Strategies

Отвечает за анализ рынка MOEX, поиск торговых возможностей и выбор стратегий для последующих агентов (риск, исполнение, портфель).

## Вход

- `bus/role2_input.json` (опционально) — watchlist, risk budget, предпочитаемые стратегии
- Пример: `bus/role2_input.example.json`

## Выход (в `bus/`)

| Файл | Назначение |
|------|------------|
| `role2_market_state_*.json` | Снимок рынка по инструментам |
| `role2_opportunities_*.json` | Ранжированные возможности |
| `role2_strategy_plan_*.json` | Назначения стратегий для исполнения |
| `*_latest.json` | Последний прогон (удобно для других ролей) |

## Запуск

```bash
cd MOEX-hack
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m role2_market.cli --input bus/role2_input.example.json --print
```

Офлайн-демо без сети:

```bash
python examples/run_role2_offline.py
```

## Стратегии

- `momentum` — следование тренду
- `mean_reversion` — возврат к среднему при слабом тренде
- `breakout` — пробой при повышенной волатильности
- `hold` — без активной позиции

## Интеграция с другими ролями

- **Role 1 (Data)**: может передать `universe` в `role2_input.json`
- **Role 3+ (Risk / Execution)**: читают `role2_strategy_plan_latest.json`

Схема контракта: `contracts/role2_strategy_plan.schema.json`
