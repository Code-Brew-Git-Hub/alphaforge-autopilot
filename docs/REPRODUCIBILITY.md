# Reproducibility

Как воспроизвести и проверить решения агента на автономном прогоне.

## Конфигурация

- Все параметры — в `configs/*.yaml` (версионируются в git).
- Секреты — только в `.env` (ключи из `.env.example`) или GitLab CI/CD, не в репозитории.

## Один торговый цикл

Каждый вызов `AgentLoop.run_cycle()` создаёт **`DecisionTrace`** с полями:

| Поле | Содержание |
|------|------------|
| `cycle_id` | UUID цикла |
| `market_snapshot` | Цены, свечи, источник (`mock` / `arenago`) |
| `top_opportunities` | Top-5 opportunities с thesis |
| `strategy_votes` | Council decisions |
| `portfolio_state` | Cash, positions после reconcile |
| `risk_report` | checks, approved, risk_mode |
| `trade_decision` | action, symbol, quantity, reason |
| `order_result` | Статус заявки, fill, message |
| `turnover_state` | current_rub, target_rub, progress |
| `agent_status` | mode, stage, heartbeat |

## Где искать следы

1. **JSONL (полный trace):**  
   `{data_dir}/decision_traces/decision_traces.jsonl`

2. **SQLite (индекс для API):**  
   `{data_dir}/alphaforge.db` — таблицы `decisions`, `orders`, `risk_reports`, `opportunities`, `portfolio_snapshots`

3. **Black box (сырое событие):**  
   `{data_dir}/black_box/black_box.jsonl` — `cycle_completed` + dump trace

4. **Checkpoint:**  
   `{data_dir}/state_checkpoints/trading_core_state.json`

## Восстановление после рестарта

При старте `AgentLoop`:

```python
self.turnover_state = recovery.load_turnover(...)
self.cycle_index = recovery.load_cycle_index()
self.recovery.restore_engine(self.execution)
```

Портфель каждый цикл запрашивается у брокера заново — не дублируется в checkpoint намеренно.

## Проверка воспроизводимости локально

```bash
python run_agent.py --mode mock --cycles 2 --interval 0
# остановить, снова запустить — turnover должен продолжиться
python -c "
from pathlib import Path
from alphaforge.ops.state_checkpoint import StateCheckpointWriter
w = StateCheckpointWriter(Path('storage/state_checkpoints'))
print(w.load())
"
```

Автотест: `tests/test_recovery_checkpoint.py`.

## LLM (когда будет подключена)

- Торговое ядро не вызывает LLM для sizing и ордеров.
- Результаты LLM — только в `DecisionTrace.llm_result` / AI audit log (планируется в `ai/`).
- При недоступности провайдера — deterministic path в `AgentLoop` без изменения execution.

## Broker payloads

Сырые JSON ArenaGo **не** попадают в decision trace — только нормализованные `MarketSnapshot`, `OrderResult` и т.д. Сырые ответы можно добавлять в black box при необходимости отладки.
