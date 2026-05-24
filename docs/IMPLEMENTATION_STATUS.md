# Статус реализации vs общий промпт

Документ сверяет текущий код с требованиями из «Общий промпт.md`, PDF хакатона и [HACKATHON_COMPLIANCE.md](HACKATHON_COMPLIANCE.md).  
**Обновлено:** 2026-05-24 · **Легенда:** ✅ готово / рабочий каркас · ⚠️ частично · ❌ ещё не сделано

---

## Соответствие ключевым требованиям

| Требование | Статус | Где в коде / комментарий |
|------------|--------|---------------------------|
| Автономная торговля через ArenaGo | ✅ | `run_agent.py` → `AgentLoop` → `TradeDecisionEngine` → `ExecutionEngine` → `ArenaGoBroker`; live sandbox — проверить с `SANDBOX_API_KEY` |
| Universe 20 бумаг | ✅ | `configs/universe.yaml` (LKOH = LKH в PDF) |
| Состояние в `/data` | ✅ | `resolve_data_dir()` → `Storage`; fallback `./storage` локально |
| Dockerfile для деплоя | ✅ | корневой `Dockerfile`, `entrypoint.sh`, `VOLUME ["/data"]` |
| Pydantic-схемы между слоями | ✅ | `alphaforge/core/schemas.py` |
| ArenaGo только в broker adapter | ✅ | `alphaforge/brokers/arenago.py`, `tests/test_arenago_broker.py` |
| API/Dashboard не вызывают trading core | ✅ | `alphaforge/api/main.py`, `alphaforge/dashboard/app.py` — только чтение |
| Decision Trace на каждый цикл | ✅ | `DecisionTraceWriter`, JSONL + SQLite |
| Восстановление после рестарта | ✅ | `RecoveryManager`: cycle_index, turnover, drawdown, wash tracker, execution safe mode |
| Оборот > 10 млн ₽ без накрутки | ⚠️ | `TurnoverGovernor` + `WashTradeTracker` (persist в checkpoint); цель — на этапе 2 торговлей; **при превышении 10M агент не останавливается** |
| LLM вне критического пути | ⚠️ | `configs/ai.yaml` → `controls_trading: true`; при сбое LLM — algorithmic fallback в `TradeDecisionEngine`; заявки только через `RiskFirewall` + `ExecutionEngine` |
| Fallback при сбоях | ✅ | исключение цикла → HOLD + LOCKDOWN; execution safe mode; legacy scoring при падении pipeline |
| pytest-тесты | ✅ | **63 теста** (`python -m pytest tests/ -q`) |

---

## Pipeline (полный цикл из промпта)

```text
ArenaGo → universe → features → regimes → opportunities → thesis → council
→ portfolio → risk → turnover → execution → positions → trace → checkpoint → memory → dashboard
```

| Этап | Статус | Реализация сейчас |
|------|--------|-------------------|
| ArenaGo / market data | ✅ | `ArenaGoBroker`; ALGOPACK/ISS — `moex_market/`, `alphaforge/market/algopack_feed.py` |
| Fixed 20-asset universe | ✅ | `configs/universe.yaml` + фильтр в broker |
| Feature engine | ✅ | `alphaforge/market/feature_engine.py` через `MarketAnalysisPipeline` |
| Market regime / session | ✅ | `regime_detector.py`, `regime_playbooks.py`, `session_state.py` |
| Opportunity ranking | ✅ | `opportunities/radar.py`, `ranking.py`, `trade_thesis.py` |
| Strategy council | ✅ | `strategies/council.py` + momentum / mean_reversion / breakout / trend_pullback / defensive_exit |
| Portfolio brain | ✅ | `portfolio/brain.py` — allocator, heat, rebalancer, rotation |
| Risk firewall | ✅ | `risk/firewall.py` — constitution, what-if exposure, drawdown |
| Turnover governor | ✅ | `competition/turnover_governor.py`; учёт BUY и SELL fill |
| Execution engine | ✅ | `execution/engine.py`, tracker, partial fills, order quality |
| Position manager | ✅ | `execution/position_manager.py` reconcile remote/local |
| Decision trace | ✅ | `memory/decision_trace.py` |
| State checkpoint | ✅ | `ops/state_checkpoint.py` v2 (turnover, drawdown, wash) |
| Adaptive memory | ⚠️ | `memory/adaptive_memory.py` — модуль и тесты есть, **не вызывается из `AgentLoop`** |
| Dashboard / reports | ⚠️ | Streamlit (`dashboard/app.py`) + FastAPI read API; `scripts/export_report.py` |
| Отдельный CLI анализа | ✅ | `python -m moex_market` (`MoexBusPipeline`, offline-тесты) |

---

## Оркестрация цикла

`AgentLoop` — тонкий оркестратор; тяжёлая логика вынесена:

| Компонент | Файл | Роль |
|-----------|------|------|
| Рыночный анализ | `market_analysis_pipeline.py` | features → opportunities → council; fallback — `legacy_market_analysis.py` |
| Решение о сделке | `core/trade_decision_engine.py` | PortfolioBrain + LLM advisor + algorithmic fallback + RiskFirewall |
| Исполнение | `execution/engine.py` | submit, retries, safe mode |
| Compliance | `compliance/rule_compliance.py` | stage, licenses, storage; wash — в `_merge_rule_check` |

Поддерживаются действия **BUY / ADD / SELL / REDUCE / CLOSE** (см. `agent_loop.py`).

---

## Проверка ключевых модулей

### `alphaforge/brokers/arenago.py` — ✅

- Соответствует `docs/API-Methods.md`: submit_order, trades, positions, bots.
- Retry на 5xx, ключ только из `SANDBOX_API_KEY`.
- **Ограничения:** кэш статуса заявок; синтетические свечи при пустом рынке; `cancel_order` — no-op.

### `alphaforge/execution/engine.py` — ✅

- Retries, safe mode, `normalize_fill`; состояние в checkpoint.

### `alphaforge/ops/recovery_manager.py` — ✅

- Восстанавливает: `cycle_index`, `TurnoverState`, `DrawdownTracker`, `WashTradeTracker`, execution safe mode.
- Позиции — с брокера каждый цикл (by design).

### `alphaforge/core/agent_loop.py` — ✅ (оркестратор)

- Полный контур с `MarketAnalysisPipeline` и `TradeDecisionEngine`.
- `latest_prices` из `MarketSnapshot` для sizing и reconcile.
- Turnover и wash tracker обновляются на любом исполненном fill.
- LLM post-hoc explanation (`AIAnalyst`), если `controls_trading` и LLM не участвовали в решении.

### `alphaforge/ai/` — ⚠️

- `LLMTradingAdvisor`, `LLMProviderRouter`, polza/openrouter, budget guard, session gate (after hours).
- При недоступности LLM — детерминированный fallback (логируется в trace).
- Заявки в брокер LLM **не** отправляет напрямую.

### `alphaforge/memory/*` — ✅

- SQLite + JSONL под `/data` (или `./storage`).
- Black box, decision traces, checkpoints.

### `moex_market/` — ✅ (пакет вне hot path агента)

- ALGOPACK/ISS, opportunity/strategy engines для offline и bus-export.
- Агент использует `MarketAnalysisPipeline` в alphaforge; снимки — `bus_snapshot_export.py`.

### `run_agent.py` — ✅

- Режимы `mock` | `paper` | `sandbox`.
- Проверка `SANDBOX_API_KEY` для sandbox.

---

## Архитектурные правила (10 пунктов промпта)

| # | Правило | Статус |
|---|---------|--------|
| 1 | Схемы из `schemas.py` | ✅ |
| 2 | Без случайных dict между слоями | ✅ в pipeline-модулях |
| 3 | Параметры в YAML | ✅ `configs/*.yaml` |
| 4 | ArenaGo только в `arenago.py` | ✅ |
| 5 | Dashboard/API не торгуют | ✅ |
| 6 | LLM не ставит заявки напрямую | ✅ (через advisor + firewall); опционально управляет выбором при `controls_trading: true` |
| 7 | Логирование в Decision Trace | ✅ |
| 8 | Сбой → fallback, не crash | ✅ цикл; процесс без внешнего supervisor |
| 9–10 | Лёгкий стек | ✅ |

---

## Команды проверки

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
python scripts/smoke_test.py
python scripts/validate_deploy.py
python run_agent.py --mode mock --cycles 3 --interval 0
python run_agent.py --mode sandbox --cycles 1   # нужен SANDBOX_API_KEY
python -m moex_market --data-source auto --universe SBER GAZP --print
```

---

## Оборот 10 млн ₽ (важно)

- `turnover_target_rub: 10000000` в `configs/competition.yaml` — **минимум** для этапа 2.
- При `progress >= 1.0` режим «догоняем оборот» (`OPPORTUNITY`) отключается; **торговля не останавливается**.
- `current_rub` продолжает расти; в trace пишется `TurnoverState`.

---

## Приоритетный backlog

1. **Live sandbox** — один прогон с реальным `SANDBOX_API_KEY` и проверкой имён bot/portfolio в `arenago.yaml`.
2. **Подключить `AdaptiveTradingMemory`** к council / post-trade (сейчас только unit-тесты).
3. **Расширить risk-стек в цикле** — `smart_exit`, `kill_switch`, `overtrading` (модули есть, не все в `AgentLoop`).
4. **Качество alpha и оборот** — операционная настройка на этапе 2, не инфраструктура.
5. **Секреты** — ALGOPACK/POLZA только в `.env` / GitLab CI, не в коммите `market_data.yaml`.
6. **Документация demo** — актуализировать [DEMO_SCRIPT.md](DEMO_SCRIPT.md) под pipeline + LLM fallback.

---

## Связанные документы

- [ARCHITECTURE.md](ARCHITECTURE.md) — схема модулей и поток данных
- [HACKATHON_COMPLIANCE.md](HACKATHON_COMPLIANCE.md) — сверка с PDF хакатона
- [API-Methods.md](API-Methods.md) — контракт ArenaGo
- [DEPLOYMENT.md](DEPLOYMENT.md) — Docker и `/data`
- [RULE_COMPLIANCE.md](RULE_COMPLIANCE.md) — правила соревнования
- [ALGOPACK.md](ALGOPACK.md) — рыночные данные MOEX
