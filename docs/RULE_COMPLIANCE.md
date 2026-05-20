# Rule Compliance

Правила соревнования и как они отражены в коде (на момент MVP).

## 1. Автономная торговля

**Правило:** агент сам управляет портфелем и выставляет заявки в ArenaGo.

**Реализация:** `run_agent.py` → `AgentLoop.run_forever()` → `ExecutionEngine.submit()` → `ArenaGoBroker.place_order()`.

**Пробел:** логика решений пока упрощённый scaffold; для финала нужны полноценные `risk/`, `strategies/`, `competition/turnover_governor.py`.

## 2. Запрет удалённого управления на автономном этапе

**Правило:** нельзя вручную менять портфель снаружи во время автономного теста.

**Реализация:**

- FastAPI и Streamlit — **read-only** (нет endpoints на `place_order`).
- `RuleCheckResult` в trace помечает `remote_manual_control: PASS` (пока статическая заглушка).

**TODO:** `compliance/` — реальная проверка stage из `competition.yaml` (`remote_manual_control_allowed_stage_2: false`).

## 3. Хранение в `/data`

**Правило:** БД, кэш, логи, checkpoint — на volume `/data`.

**Реализация:** `resolve_data_dir()` в `alphaforge/core/config.py`, `Storage` в `memory/storage.py`.

Локально при недоступности `/data` используется `./storage` (`local_storage_root`).

## 4. Оборот > 10 000 000 ₽ без накрутки

**Правило:** набрать оборот честной торговлей.

**Реализация:**

- Цель: `competition.yaml` → `turnover_target_rub: 10000000`.
- Учёт: `TurnoverState` в `AgentLoop` (notional по fill).
- **Не реализовано:** `turnover_governor` — лимиты частоты, анти round-trip wash, связка с alpha/risk.

## 5. Dockerfile

**Правило:** сдача через Docker.

**Реализация:** корневые `Dockerfile`, `entrypoint.sh`.

## 6. Лицензии моделей и библиотек

**Правило:** только технологии с коммерчески допустимой лицензией.

**Реализация:** см. [MODEL_LICENSES.md](MODEL_LICENSES.md). LLM-провайдер — опциональный слой, не в critical path.

## 7. LLM не в критическом пути

**Правило:** при падении LLM агент работает детерминированно.

**Реализация:** `AgentLoop` не вызывает LLM. Поле `llm_result` в `DecisionTrace` зарезервировано.

## 8. Воспроизводимость

**Правило:** каждое решение объяснимо.

**Реализация:** `DecisionTrace` на цикл — JSONL + SQLite. См. [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## 9. Universe 20 бумаг

**Правило:** только тикеры из списка организаторов.

**Реализация:** `configs/universe.yaml`; `ArenaGoBroker` отклоняет символы вне списка instruments.

## Чеклист перед stage 2

- [ ] `turnover_governor` реализован и покрыт тестами
- [ ] Risk constitution применяется (не только в YAML)
- [ ] Sandbox прогон ≥ N циклов без падения процесса
- [ ] Checkpoint проверен после `docker restart`
- [ ] Dashboard показывает trace последних циклов
