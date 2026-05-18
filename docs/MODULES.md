# Справочник модулей

Краткое описание каждого пакета и **файлов, которые уже содержат рабочий код** (не только README).

## `alphaforge/core/`

| Файл | Назначение |
|------|------------|
| `schemas.py` | **Главный контракт** — все DTO между слоями |
| `agent_loop.py` | Orchestrator одного торгового цикла (MVP pipeline) |
| `config.py` | YAML loader, `.env`, `resolve_data_dir()` |
| `clock.py` | UTC timestamps |
| `errors.py` | `BrokerError` и др. |
| `logger.py` | Настройка logging |
| `event_bus.py` | Заготовка шины событий |

## `alphaforge/brokers/`

| Файл | Назначение |
|------|------------|
| `base.py` | `BrokerAdapter` ABC |
| `arenago.py` | **ArenaGo HTTP** (единственное место) |
| `mock.py` | Детерминированный mock-рынок |
| `paper.py` | Paper trading |

## `alphaforge/execution/`

| Файл | Назначение |
|------|------------|
| `engine.py` | Submit с retry + safe mode |
| `order_tracker.py` | Аудит событий заявок в SQLite |
| `position_manager.py` | Reconcile remote vs local portfolio |
| `partial_fills.py` | Нормализация статуса fill |
| `order_quality.py` | Telemetry score после submit |

## `alphaforge/ops/`

| Файл | Назначение |
|------|------------|
| `recovery_manager.py` | Load/save trading core state |
| `state_checkpoint.py` | JSON checkpoint в `/data/state_checkpoints/` |
| `heartbeat.py` | Обновление `AgentStatus.last_heartbeat` |

## `alphaforge/memory/`

| Файл | Назначение |
|------|------------|
| `storage.py` | SQLite + директории под `/data` |
| `decision_trace.py` | Запись `DecisionTrace` (JSONL + таблицы) |
| `trade_black_box.py` | Сырые события цикла в JSONL |

## `alphaforge/api/` и `alphaforge/dashboard/`

| Компонент | Назначение |
|-----------|------------|
| `api/main.py` | FastAPI: `/health`, `/portfolio`, `/decisions`, … — **только чтение** |
| `dashboard/app.py` | Streamlit UI для демо |

## Пакеты-заготовки (ожидают реализацию командой)

| Пакет | Планируемая роль |
|-------|------------------|
| `market/` | Feature engine, regimes, playbooks |
| `opportunities/` | Ranking, alpha score, thesis |
| `strategies/` | Стратегии + strategy council |
| `portfolio/` | Portfolio brain, allocation |
| `risk/` | Risk firewall, constitution |
| `competition/` | **Turnover governor**, scoring |
| `ai/` | LLM advisory (не execution) |
| `compliance/` | Rule checks по stage |
| `reports/` | Экспорт отчётов для экспертов |

## Entry points (корень репозитория)

| Скрипт | Действие |
|--------|----------|
| `run_agent.py` | Главный автономный агент |
| `run_paper.py` | Paper-сессия |
| `run_backtest.py` | Backtest |
| `run_dashboard.py` | Streamlit |
| `scripts/smoke_test.py` | Быстрая проверка окружения |

## Связь с ArenaGo

Реализация методов API → методы `ArenaGoBroker`:

| API | Метод брокера |
|-----|----------------|
| `GET /api/bots` | `_cash_for_bot` |
| `GET /api/positions/{portfolio}` | `get_portfolio`, `get_market_data` |
| `GET /api/trades/{portfolio}` | `get_market_data` |
| `POST /api/submit_order` | `place_order` |

Детали запросов/ответов: [API-Methods.md](API-Methods.md).
