# Architecture

AlphaForge Autopilot — **модульный event-driven monolith** (не микросервисы). Все доменные объекты проходят через Pydantic-модели в `alphaforge/core/schemas.py`.

## Полный pipeline (целевая картина)

```mermaid
flowchart LR
  AG[ArenaGo API] --> BR[BrokerAdapter]
  BR --> MD[Market / Features]
  MD --> OP[Opportunities]
  OP --> TH[Trade Thesis]
  TH --> SC[Strategy Council]
  SC --> PB[Portfolio Brain]
  PB --> RF[Risk Firewall]
  RF --> TG[Turnover Governor]
  TG --> EX[Execution Engine]
  EX --> PM[Position Manager]
  PM --> DT[Decision Trace]
  DT --> ST[Storage / API]
  DT --> CP[State Checkpoint]
  CP --> RM[Recovery Manager]
  AM[Adaptive Memory] -.-> OP
  ST --> DB[(SQLite + JSONL /data)]
  DB --> API[FastAPI read API]
  DB --> UI[Streamlit Dashboard]
```

## Что реализовано сейчас (MVP vertical slice)

Текущий рабочий контур сосредоточен в **`AgentLoop`** + **`execution/`** + **`brokers/`** + **`ops/`** + **`memory/`**:

```text
BrokerAdapter.get_market_data / get_portfolio
    → AgentLoop (inline features, opportunities, council, risk)
    → ExecutionEngine.submit
    → DecisionTraceWriter + TradeBlackBox
    → RecoveryManager.save
```

Остальные пакеты (`market/`, `opportunities/`, `strategies/`, `portfolio/`, `risk/`, `competition/`, `ai/`) — **заготовки README** для параллельной работы команды.

## Границы модулей

| Пакет | Ответственность | Зависит от |
|-------|-----------------|------------|
| `core/` | Схемы, конфиг, clock, `AgentLoop` orchestrator | schemas |
| `brokers/` | Только внешний мир (ArenaGo, paper, mock) | `BrokerAdapter` |
| `execution/` | Заявки, retries, safe mode, partial fills | broker, storage |
| `ops/` | Heartbeat, checkpoint, recovery | storage |
| `memory/` | Trace, black box, SQLite | schemas, storage |
| `api/` | Read-only HTTP | storage |
| `dashboard/` | Read-only UI | storage / API |

**Запрещено:** вызывать `place_order` из API, dashboard или LLM-слоя.

## Broker boundary

```python
# alphaforge/brokers/base.py
class BrokerAdapter(ABC):
    get_universe() -> List[Instrument]
    get_market_data(cycle_id: str) -> MarketSnapshot
    get_portfolio() -> PortfolioState
    place_order(order: OrderRequest) -> OrderResult
    get_order_status(broker_order_id: str) -> OrderResult
    cancel_order(broker_order_id: str) -> OrderResult
```

Реализации:

| Класс | Режим | Назначение |
|-------|-------|------------|
| `MockBroker` | `mock` | Локальная разработка без сети |
| `PaperBroker` | `paper` | Симуляция сделок |
| `ArenaGoBroker` | `sandbox` | Боевой sandbox MOEX hackathon |

ArenaGo HTTP **только** в `alphaforge/brokers/arenago.py`. См. [API-Methods.md](API-Methods.md).

## Один цикл агента

1. `ExecutionEngine.on_cycle_start()` — тик safe mode cooldown.
2. `broker.get_market_data(cycle_id)` → `MarketSnapshot`.
3. Features / opportunities / council (сейчас внутри `AgentLoop`).
4. `broker.get_portfolio()` + `PositionManager.reconcile` с последним snapshot из SQLite.
5. Risk + `TradeDecision` → при approve BUY → `ExecutionEngine.submit`.
6. Обновление `TurnoverState` по fill notional.
7. Сборка `DecisionTrace` → JSONL + таблицы.
8. `RecoveryManager.save` → `data/state_checkpoints/trading_core_state.json`.

При исключении в шагах 2–6: HOLD, `RiskMode.LOCKDOWN`, trace всё равно пишется.

## Execution safe mode

`ExecutionEngine` после `safe_mode_threshold` (по умолчанию 5) подряд неуспешных submit переходит в safe mode на `safe_mode_cooldown_cycles` циклов — новые заявки отклоняются с `execution_safe_mode`. Счётчики переживают рестарт через checkpoint.

## Хранение данных (`/data`)

`alphaforge/memory/storage.py` создаёт:

```text
/data/   (или ./storage локально)
  alphaforge.db          # SQLite: agent_status, portfolio_snapshots, decisions, ...
  decision_traces/decision_traces.jsonl
  black_box/black_box.jsonl
  state_checkpoints/trading_core_state.json
  logs/
  reports/
```

Путь: `ALPHAFORGE_DATA_DIR` → `competition.storage_root` → `/data`, с fallback на `local_storage_root`.

## Конфигурация

Все `configs/*.yaml` подхватываются `ConfigLoader.load_all()`. Ключевые файлы:

| Файл | Содержимое |
|------|------------|
| `universe.yaml` | 20 тикеров |
| `arenago.yaml` | URL, bot, portfolio, retries |
| `risk_constitution.yaml` | лимиты позиций (должны применяться в risk firewall) |
| `competition.yaml` | stage, turnover target, storage_root |
| `app.yaml` | интервал цикла, log level |

## Режимы запуска

| Режим | Команда | Broker |
|-------|---------|--------|
| mock | `python run_agent.py --mode mock` | MockBroker |
| paper | `python run_agent.py --mode paper` | PaperBroker |
| sandbox | `python run_agent.py --mode sandbox` | ArenaGoBroker |
| MOEX market bus | `python -m moex_market --print` | ISS / ALGOPACK (без торговли) |

Секреты: `.env` (`SANDBOX_API_KEY`, …). Остальное: `configs/*.yaml`.

## Тесты и качество

```bash
python -m pytest tests/ -q
```

- `test_arenago_broker.py` — mock transport httpx
- `test_recovery_checkpoint.py` — checkpoint + restore turnover
- `test_smoke.py` — импорт и один цикл mock

Подробный аудит: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).
