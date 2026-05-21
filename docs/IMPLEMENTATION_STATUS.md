# Статус реализации vs общий промпт

Документ сверяет текущий код с требованиями из «Общий промпт.md» и PDF хакатона.  
**Легенда:** ✅ готово / рабочий каркас · ⚠️ частично · ❌ ещё не сделано

---

## Соответствие ключевым требованиям

| Требование | Статус | Где в коде / комментарий |
|------------|--------|---------------------------|
| Автономная торговля через ArenaGo | ⚠️ | `run_agent.py --mode sandbox`, `ArenaGoBroker` — адаптер готов; логика сделок пока в scaffold `AgentLoop` |
| Universe 20 бумаг | ✅ | `configs/universe.yaml` (LKOH, SBER, … PIKK) |
| Состояние в `/data` | ✅ | `resolve_data_dir()` → `Storage` под `storage_root` из `competition.yaml` |
| Dockerfile для деплоя | ✅ | корневой `Dockerfile`, `entrypoint.sh` |
| Pydantic-схемы между слоями | ✅ | `alphaforge/core/schemas.py` |
| ArenaGo только в broker adapter | ✅ | `alphaforge/brokers/arenago.py`, тесты `tests/test_arenago_broker.py` |
| API/Dashboard не вызывают trading core | ✅ | `alphaforge/api/main.py` — только чтение SQLite |
| Decision Trace на каждый цикл | ✅ | `DecisionTraceWriter`, JSONL + таблицы |
| Восстановление после рестарта | ⚠️ | `RecoveryManager` + `state_checkpoints/trading_core_state.json` — turnover, cycle_index, safe mode execution |
| Оборот > 10 млн ₽ без накрутки | ⚠️ | `TurnoverGovernor` + `WashTradeTracker`; эвристика wash в trace |
| LLM вне критического пути | ✅ | LLM не вызывается в `AgentLoop` |
| Fallback при сбоях | ⚠️ | исключения в цикле → HOLD + LOCKDOWN; execution safe mode после серии ошибок |
| pytest-тесты | ✅ | 6 тестов, `tests/test_arenago_broker.py`, `test_recovery_checkpoint.py`, `test_smoke.py` |

---

## Pipeline (полный цикл из промпта)

```text
ArenaGo → universe → features → regimes → opportunities → thesis → council
→ portfolio → risk → turnover → execution → positions → trace → checkpoint → memory → dashboard
```

| Этап | Статус | Реализация сейчас |
|------|--------|-------------------|
| ArenaGo / market data | ✅ | `ArenaGoBroker.get_market_data`, `get_portfolio` |
| Fixed 20-asset universe | ✅ | YAML + фильтр символов в broker |
| Feature engine | ⚠️ | встроено в `AgentLoop._build_features` (mock-формулы) |
| Market regime playbooks | ⚠️ | regime в `FeatureSet`, без отдельного модуля `market/` |
| Opportunity ranking | ⚠️ | `AgentLoop._rank_opportunities` |
| Trade thesis | ⚠️ | генерируется в opportunity scaffold |
| Strategy council | ⚠️ | `AgentLoop._vote` |
| Portfolio brain | ❌ | нет `portfolio/brain.py` |
| Risk firewall | ⚠️ | упрощённые checks в `_plan_and_check` |
| Turnover governor | ⚠️ | `competition/turnover_governor.py` + wash tracker |
| Execution engine | ✅ | `execution/engine.py`, tracker, partial fills, order quality |
| Position manager | ✅ | `execution/position_manager.py` reconcile |
| Decision trace | ✅ | `memory/decision_trace.py` |
| State checkpoint | ✅ | `ops/state_checkpoint.py`, `ops/recovery_manager.py` |
| Adaptive memory | ❌ | только storage + black box JSONL |
| Dashboard / reports | ⚠️ | Streamlit + FastAPI read API |

---

## Проверка реализованных модулей (роль Trading Core)

### `alphaforge/brokers/arenago.py` — ✅ в целом корректно

- Соответствует `docs/API-Methods.md`: `POST /api/submit_order`, `GET /api/trades/{portfolio}`, `GET /api/positions/{portfolio}`, `GET /api/bots`.
- Retry на 5xx и сетевые ошибки, ключ из env.
- `place_order` возвращает `OrderResult`, не бросает на бизнес-ошибках API (`error` в JSON).
- **Ограничения (осознанные):**
  - Нет отдельного endpoint статуса заявки — кэш `_order_cache` + `get_order_status` с заглушкой.
  - `get_market_data` строит свечи из сделок; если сделок нет — синтетические свечи с `random` (только для пустого рынка, не для prod-логики).
  - `cancel_order` — no-op с сообщением (рыночный поток ArenaGo).

### `alphaforge/execution/engine.py` — ✅

- Retries, safe mode, `normalize_fill`, quality telemetry.
- Состояние safe mode сохраняется через `RecoveryManager`.

### `alphaforge/ops/recovery_manager.py` + `state_checkpoint.py` — ⚠️

- Восстанавливает: `cycle_index`, `TurnoverState`, `consecutive_failures`, `safe_mode_remaining_cycles`.
- **Не восстанавливает:** позиции портфеля (берутся с брокера каждый цикл — это OK), открытые заявки.

### `alphaforge/core/agent_loop.py` — ⚠️ scaffold

**Сильные стороны:**

- Полный вертикальный срез: market → opportunity → council → risk → order → trace → checkpoint.
- Обработка исключений цикла без падения процесса.
- Turnover накапливается при успешном BUY fill.

**Замечания (нужно доработать команде):**

1. **`max_position_size` / `max_total_exposure`** загружаются в `AgentLoopConfig`, но **не используются** в `_plan_and_check` (только cash + risk_reward + blocked).
2. **Цена для sizing:** если нет позиции по символу, используется fallback `100.0` вместо `market_snapshot.latest_prices` — завышает/занижает quantity.
3. Только **BUY**, нет SELL / ребалансировки.
4. **`RuleCheckResult`** — `RuleComplianceService` (stage, storage, licenses, turnover); wash — WARN в checks.
5. Нет вызова отдельных модулей `risk/`, `competition/`, `strategies/` — логика inline (допустимо для MVP, не для финала).

### `alphaforge/memory/*` — ✅

- SQLite + JSONL под `/data` (или `./storage` локально).
- Каждый trace пишет portfolio, opportunities, risk, decisions, orders, agent_status.

### `run_agent.py` — ✅

- Режимы `mock` | `paper` | `sandbox`.
- Проверка `SANDBOX_API_KEY` для sandbox.

---

## Архитектурные правила (10 пунктов промпта)

| # | Правило | Статус |
|---|---------|--------|
| 1 | Схемы из `schemas.py` | ✅ |
| 2 | Без случайных dict между слоями | ✅ в новых модулях |
| 3 | Параметры в YAML | ✅ `configs/*.yaml` |
| 4 | ArenaGo только в `arenago.py` | ✅ |
| 5 | Dashboard/API не торгуют | ✅ |
| 6 | LLM не ставит заявки | ✅ (LLM не подключена) |
| 7 | Логирование в Decision Trace | ✅ |
| 8 | Сбой → fallback, не crash | ⚠️ цикл да; процесс `run_forever` без supervisor |
| 9–10 | Лёгкий стек | ✅ |

---

## Команды проверки

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
python run_agent.py --mode mock --cycles 3 --interval 0
python run_agent.py --mode sandbox --cycles 1   # нужен SANDBOX_API_KEY
```

---

## Приоритетный backlog (по промпту)

1. Усилить анти-wash (persist tracker, связка с risk firewall).
2. Вынести feature/opportunity/council из `AgentLoop` в `market/`, `opportunities/`, `strategies/`.
3. **`risk/firewall.py`** — применить `risk_constitution.yaml` (position size, exposure, drawdown).
4. Исправить pricing в `_plan_and_check` через `latest_prices`.
5. Portfolio brain + SELL / rebalance.
6. LLM advisory слой с deterministic fallback (`ai/`).
7. Расширить `RuleCheckResult` под stage_2 (no remote control).

---

## Связанные документы

- [ARCHITECTURE.md](ARCHITECTURE.md) — схема модулей и поток данных
- [API-Methods.md](API-Methods.md) — контракт ArenaGo
- [DEPLOYMENT.md](DEPLOYMENT.md) — Docker и `/data`
- [RULE_COMPLIANCE.md](RULE_COMPLIANCE.md) — правила соревнования
