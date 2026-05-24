# Соответствие требованиям хакатона

Сверка с [Full_description_of_the_competition_task.md](Full_description_of_the_competition_task.md) по состоянию репозитория.

## Обязательные требования

| Требование | Статус | Реализация |
|------------|--------|------------|
| Автономный агент на ArenaGo | ✅ | `run_agent.py` → `AgentLoop` → `ExecutionEngine` → `ArenaGoBroker` |
| Максимизация стоимости портфеля | ⚠️ | Логика в `PortfolioBrain`, `AgentLoop`; качество alpha — в разработке |
| Деплой на серверах организаторов | ✅ | `Dockerfile`, `entrypoint.sh`, GitLab Pipeline |
| Торги в часы реальной биржи | ✅ | Агент крутится непрерывно; сессия — `TradingSessionStateMachine` (alphaforge) |
| Universe 20 бумаг | ✅ | `configs/universe.yaml` (LKOH = LKH в PDF) |
| API-ключ только через `SANDBOX_API_KEY` | ✅ | `run_agent.py`, `alphaforge/brokers/arenago.py` |
| Постоянное хранилище `/data` | ✅ | `resolve_data_dir()`, SQLite + JSONL + checkpoints |
| Dockerfile в корне | ✅ | `Dockerfile` |
| Нет удалённого управления на этапе 2 | ✅ | API/dashboard read-only; `RuleComplianceService` + `competition.yaml` |
| Оборот > 10 млн ₽ (этап 2) | ⚠️ | `TurnoverGovernor`, учёт в цикле; цель `turnover_target_rub: 10000000` |
| Без искусственного разгона оборота | ⚠️ | `WashTradeTracker` + `artificial_turnover_warning` в trace |
| Коммерческие лицензии | ✅ | `ModelComplianceChecker`, [MODEL_LICENSES.md](MODEL_LICENSES.md) |
| Восстановление после перезапуска | ✅ | `RecoveryManager`, checkpoint в `/data/state_checkpoints/` |

## Рекомендуемые (не обязательные)

| Требование | Статус | Реализация |
|------------|--------|------------|
| polza.ai (LLM) | ✅ | `alphaforge/ai/`, опционально, вне critical path |
| ALGOPACK | ✅ | `moex_market/algopack_client.py`, [ALGOPACK.md](ALGOPACK.md) |

## Дисквалификация — контроль

| Правило | Статус |
|---------|--------|
| Удалённое управление портфелем на автономном этапе | ✅ Нет trading endpoints в API |
| Лицензии на модели/технологии | ✅ Проверка в `RuleComplianceService` |

## Инфраструктура

| Элемент | Файл |
|---------|------|
| 4 vCPU / 16 GB / 10 GB | Ожидается на стороне организаторов |
| Volume `/data` | `VOLUME ["/data"]` в Dockerfile |
| Логи / мониторинг | `entrypoint.sh`, `/data/logs` |
| `ENABLE_OPS_BUTTONS` | Документировано в PDF; не в коде агента |

## Этапы

| Этап | Конфиг | Поведение |
|------|--------|-----------|
| 1 — dev / полуавто | `stage_1_dev` | `configs/competition.yaml` |
| 2 — автоном | `stage_2_autonomous` | Строгий rule check, оборот, no remote control |
| 3 — экспертиза | `stage_3_review` | Trace + scoring для экспертов |

## Реализованные доработки

1. `AgentLoop` вызывает `alphaforge.market_analysis_pipeline.MarketAnalysisPipeline` (fallback — legacy scoring).
2. `DrawdownTracker` + реальный `daily_drawdown` в heat meter, turnover hint и risk firewall.
3. `WashTradeTracker` сохраняется в `trading_core_state.json` (checkpoint v2).
4. CLI-пакет `moex_market` использует `MoexBusPipeline` (отдельно от `MarketAnalysisPipeline` в alphaforge).

## Проверка

```bash
python -m pytest tests/ -q
python run_agent.py --mode mock --cycles 3 --interval 0
python -m moex_market --data-source auto --universe SBER GAZP --print
```
