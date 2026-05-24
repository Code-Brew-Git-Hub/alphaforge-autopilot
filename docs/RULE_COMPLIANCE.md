# Rule Compliance

Правила соревнования и как они отражены в коде.

## 1. Автономная торговля

**Правило:** агент сам управляет портфелем и выставляет заявки в ArenaGo.

**Реализация:** `run_agent.py` → `AgentLoop.run_forever()` → `ExecutionEngine.submit()` → `ArenaGoBroker.place_order()`.

**Реализация:** `AgentLoop` вызывает `alphaforge/market_analysis_pipeline.py` каждый цикл; legacy scoring — только fallback при ошибке.

## 2. Запрет удалённого управления на автономном этапе

**Правило:** нельзя вручную менять портфель снаружи во время автономного теста.

**Реализация:**

- FastAPI и Streamlit — **read-only** (нет endpoints на `place_order`).
- `RuleComplianceService` + `CompetitionRuleGuard` проверяют stage и `remote_manual_control_allowed_stage_2: false`.

## 3. Хранение в `/data`

**Правило:** БД, кэш, логи, checkpoint — на volume `/data`.

**Реализация:** `resolve_data_dir()` в `alphaforge/core/config.py`, `Storage` в `memory/storage.py`.

Локально при недоступности `/data` используется `./storage` (`local_storage_root`).

## 4. Оборот > 10 000 000 ₽ без накрутки

**Правило:** набрать оборот честной торговлей.

**Реализация:**

- Цель: `competition.yaml` → `turnover_target_rub: 10000000`.
- Учёт: `TurnoverGovernor` + `TurnoverState` в `AgentLoop`.
- Анти-wash: `WashTradeTracker` + `artificial_turnover_warning` в `DecisionTrace.rule_check`.

## 5. Dockerfile

**Правило:** сдача через Docker.

**Реализация:** корневые `Dockerfile`, `entrypoint.sh`.

## 6. Лицензии моделей и библиотек

**Правило:** только технологии с коммерчески допустимой лицензией.

**Реализация:** `ModelComplianceChecker` в `RuleComplianceService`. См. [MODEL_LICENSES.md](MODEL_LICENSES.md).

## 7. LLM не в критическом пути

**Правило:** при падении LLM агент работает детерминированно.

**Реализация:** при `LLM_ENABLED` решение BUY/SELL/HOLD принимает `LLMTradingAdvisor`; алгоритмы дают контекст, `RiskFirewall` — обязательный veto. Без LLM — детерминированный fallback.

## 8. Воспроизводимость

**Правило:** каждое решение объяснимо.

**Реализация:** `DecisionTrace` на цикл — JSONL + SQLite. См. [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## 9. Universe 20 бумаг

**Правило:** только тикеры из списка организаторов.

**Реализация:** `configs/universe.yaml`; `ArenaGoBroker` отклоняет символы вне списка; `moex_market/universe.py` — тот же список.

## 10. ALGOPACK (рекомендация)

**Реализация:** `moex_market` с `AlgopackClient`, см. [ALGOPACK.md](ALGOPACK.md).

## Чеклист перед stage 2

- [x] `turnover_governor` реализован и покрыт тестами
- [x] `RuleComplianceService` в trace
- [x] Wash-trade эвристика в trace
- [x] Market analysis pipeline в AgentLoop
- [x] Drawdown + wash tracker в checkpoint
- [ ] Sandbox прогон ≥ N циклов без падения процесса
- [ ] Checkpoint проверен после `docker restart`
- [ ] Dashboard показывает trace последних циклов

Сводная таблица: [HACKATHON_COMPLIANCE.md](HACKATHON_COMPLIANCE.md).
