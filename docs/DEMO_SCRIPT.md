# Demo Script

Сценарий для экспертов (~10–15 минут). Показывает автономный контур и объяснимость без ручной торговли.

## Подготовка

```bash
pip install -r requirements.txt
cp .env.example .env   # SANDBOX_API_KEY для sandbox; остальное — configs/*.yaml
python -m pytest tests/ -q
```

## 1. Smoke test

```bash
python scripts/smoke_test.py
```

Ожидание: успешный импорт, mock broker, без исключений.

## 2. Mock-агент (3 цикла)

```bash
python run_agent.py --mode mock --cycles 3 --interval 0
```

Показать в консоли: старт/финиш циклов, действие `BUY` / `HOLD` / `REJECT`.

## 3. Данные на диске

Открыть `./storage` (или `/data` в Docker):

- `decision_traces/decision_traces.jsonl` — полный `DecisionTrace` на цикл
- `state_checkpoints/trading_core_state.json` — turnover + safe mode
- `alphaforge.db` — таблицы decisions, orders, risk_reports

## 4. Read API

Терминал 2:

```bash
uvicorn alphaforge.api.main:app --host 0.0.0.0 --port 8000
```

Показать в браузере или curl:

- `GET /health`
- `GET /portfolio`
- `GET /decisions?limit=5`
- `GET /risk?limit=5`
- `GET /competition`

Подчеркнуть: **нет POST для торговли**.

## 5. Dashboard

Терминал 3:

```bash
streamlit run alphaforge/dashboard/app.py
```

Показать: последние opportunities, risk, историю решений (read-only terminal).

## 6. ArenaGo sandbox (если есть ключ)

```bash
python run_agent.py --mode sandbox --cycles 1
```

Объяснить:

- HTTP только в `alphaforge/brokers/arenago.py`
- Контракт API — [API-Methods.md](API-Methods.md)
- Тесты с `httpx.MockTransport` — `tests/test_arenago_broker.py`

## 7. Архитектура (слайд / устно)

Показать [ARCHITECTURE.md](ARCHITECTURE.md):

```text
ArenaGo → BrokerAdapter → AgentLoop → Execution → DecisionTrace → /data → API/Dashboard
```

## 8. Честно про backlog

Открыть [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md):

- готово: broker, execution, ops, memory, trace
- в работе: turnover governor, полный risk firewall, вынос strategies из AgentLoop

## 9. Docker (опционально)

```bash
docker build -t alphaforge-autopilot .
docker run --rm -v "$(pwd)/storage:/data" alphaforge-autopilot agent --mode mock --cycles 2
```

## Ключевые сообщения для жюри

1. Агент **автономен** — один процесс `run_agent.py`, без ручных ордеров из UI.
2. Каждый цикл **воспроизводим** через `DecisionTrace`.
3. **Рестарт безопасен** — checkpoint turnover и execution state.
4. ArenaGo **изолирован** — смена брокера не ломает `AgentLoop`.
