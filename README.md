# AlphaForge Autopilot

**AlphaForge Autopilot** — базовый каркас автономного торгового агента для MOEX AI Hackathon / ArenaGo.

Это не финальный продукт и не набор заглушек “для красоты”. Это общий рабочий фундамент, от которого команда расходится по ролям и дальше дописывает свои зоны.

## Что уже есть в базе

- единая структура проекта;
- `core/schemas.py` как общий контракт между модулями;
- конфиги в `configs/`;
- готовность к хранению состояния в `/data`;
- `BrokerAdapter`;
- рабочий `MockBroker`;
- базовый `PaperBroker`;
- рабочий `ArenaGoBroker` (`--mode sandbox`, см. `docs/API-Methods.md`);
- минимальный автономный `AgentLoop`;
- Decision Trace и Trade Black Box;
- SQLite + JSONL storage;
- FastAPI read API;
- Streamlit dashboard;
- Dockerfile и `entrypoint.sh`;
- smoke test.

## Главная логика проекта

Агент должен работать как автономный portfolio manager:

```text
Market data
→ Opportunities
→ Strategy decision
→ Portfolio / Risk check
→ Execution
→ Decision Trace
→ Dashboard / Reports
```

На этапе разработки сначала используем `mock` и `paper` режимы. Боевой режим для хакатона — `sandbox` через ArenaGo.

## Важные правила хакатона

1. Агент должен торговать автономно.
2. На автономном этапе нельзя удалённо управлять портфелем.
3. Все постоянные данные в бою должны храниться в `/data`.
4. ArenaGo API ключ берём из переменной `SANDBOX_API_KEY`.
5. LLM не должна быть в критическом торговом пути.
6. Каждое решение должно быть воспроизводимо через Decision Trace.
7. Детали API брокера должны быть только внутри broker adapter.
8. Не используем модели/технологии с неподходящей лицензией.

## Основные режимы запуска

```bash
python run_agent.py --mode mock
python run_agent.py --mode paper
python run_agent.py --mode sandbox   # нужен SANDBOX_API_KEY
# Режим без --mode: приоритет ALPHAFORGE_MODE → app.yaml mode → mock
python run_paper.py
python -m role2_market --universe SBER GAZP --print
python scripts/smoke_test.py
```

## MOEX ALGOPACK (рыночные данные)

Для Role 2 можно подключить [ALGOPACK](https://moexalgo.github.io/) (Super Candles): ключ в `.env` как `ALGOPACK_API_KEY`, затем `python -m role2_market --universe SBER GAZP`. Подробнее: [docs/ALGOPACK.md](docs/ALGOPACK.md).

## Быстрый старт локально

### Windows Git Bash / Linux / macOS

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows Git Bash
# source .venv/bin/activate    # Linux/macOS
pip install -r requirements.txt
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 3 --interval 0
```

### API

В отдельном терминале:

```bash
uvicorn alphaforge.api.main:app --reload --host 0.0.0.0 --port 8000
```

Проверка:

```text
http://localhost:8000/health
```

### Dashboard

В отдельном терминале:

```bash
streamlit run alphaforge/dashboard/app.py
```

Это наш web trading terminal. Он должен быть read-only: смотреть можно, вручную торговать через него нельзя.

## Переменные окружения

Скопируйте `.env.example` в `.env` и при необходимости задайте **`ARENAGO_BOT`** / **`ARENAGO_PORTFOLIO`** (как в кабинете ArenaGo).

В GitLab / Docker организаторы обычно пробрасывают **`SANDBOX_API_KEY`**. Для автономной недели задайте **`ALPHAFORGE_STAGE=stage_2_autonomous`**.

Полная таблица переменных и чек-лист деплоя: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Основные переменные:

```text
SANDBOX_API_KEY          # обязателен для sandbox
ALPHAFORGE_MODE          # sandbox | mock | paper (если не передан --mode)
ALPHAFORGE_STAGE         # stage_1_dev | stage_2_autonomous | stage_3_review
ARENAGO_BOT              # опционально, перекрывает configs/arenago.yaml
ARENAGO_PORTFOLIO        # опционально
```

## ArenaGo (sandbox)

1. Имена **bot** / **portfolio** в `configs/arenago.yaml` или через env совпадают с ArenaGo.  
2. Запуск: `python run_agent.py --mode sandbox` или Docker `entrypoint.sh agent` (по умолчанию `sandbox`).  
3. Данные: **`/data`** (volume); в образе задано `ALPHAFORGE_MODE=sandbox`, ключ — только из окружения.

Подробнее: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Как команде работать дальше

Сначала все проверяют, что база запускается:

```bash
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 1 --interval 0
```

Потом каждый работает в своей ветке:

- роль 1: `feature/core-execution`;
- роль 2: `feature/market-strategies`;
- роль 3: `feature/risk-competition-memory`;
- роль 4: `feature/api-dashboard-reports`.

## Роли команды

### Роль 1 — Trading Core / ArenaGo / Execution / Ops

Отвечает за то, чтобы агент реально запускался, торговал через ArenaGo, обрабатывал ошибки API, сопровождал позиции и восстанавливался после рестарта.

### Роль 2 — Market / Opportunities / Strategies

Отвечает за то, чтобы агент находил хорошие сделки среди 20 бумаг ArenaGo: признаки, режим рынка, opportunity ranking, alpha score, стратегии и strategy council.

### Роль 3 — Portfolio / Risk / Competition / Memory / AI

Отвечает за то, чтобы агент не нарушал правила, не сливал портфель, контролировал оборот, логировал решения и адаптировался после результатов.

### Роль 4 — API / Dashboard / Reports / Docs / Demo

Отвечает за API, dashboard, отчёты, документацию и демонстрацию, чтобы эксперты быстро поняли, как работает агент.

## Правило разработки

Фича считается готовой только если:

1. использует схемы из `core/schemas.py`;
2. встроена в общий pipeline;
3. имеет обработку ошибок;
4. пишет важные данные в Decision Trace / logs;
5. не ломает `mock` режим;
6. видна через API, dashboard или отчёт.

Не делаем 100 несвязанных фич. Сначала рабочий автономный контур, потом усиление по ролям.

## Документация

| Документ | Содержание |
|----------|------------|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Pipeline, границы модулей, `/data` |
| [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) | Аудит vs общий промпт, backlog |
| [docs/MODULES.md](docs/MODULES.md) | Справочник файлов по пакетам |
| [docs/API-Methods.md](docs/API-Methods.md) | ArenaGo REST API |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Docker, sandbox, переменные |
| [docs/RULE_COMPLIANCE.md](docs/RULE_COMPLIANCE.md) | Правила хакатона |
| [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) | Воспроизводимость решений |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | Сценарий демо для экспертов |
