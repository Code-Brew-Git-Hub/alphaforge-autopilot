# Deployment

## Требования хакатона

- Деплой через **Dockerfile** в корне репозитория.
- Постоянные данные: **`/data`** (volume), см. `competition.yaml` → `storage_root`.
- Ключ ArenaGo: **`SANDBOX_API_KEY`** (не коммитить в git).

## Сборка образа

```bash
docker build -t alphaforge-autopilot .
```

## Локальный запуск (mock)

```bash
docker run --rm -v "%cd%/storage:/data" alphaforge-autopilot agent --mode mock --cycles 3
```

Linux/macOS:

```bash
docker run --rm -v "$(pwd)/storage:/data" alphaforge-autopilot agent --mode mock --cycles 3
```

## Sandbox (ArenaGo)

```bash
docker run --rm \
  -e SANDBOX_API_KEY=your_token \
  -v "$(pwd)/data:/data" \
  alphaforge-autopilot agent --mode sandbox
```

Перед первым запуском:

1. Сгенерировать токен в профиле ArenaGo → **API Token Generation**.
2. Убедиться, что `configs/arenago.yaml` содержит правильные `bot` и `portfolio` (имя бота в sandbox).
3. Universe из 20 тикеров — `configs/universe.yaml`.

## API (read-only)

```bash
docker run --rm -p 8000:8000 -v "$(pwd)/data:/data" alphaforge-autopilot api
```

Проверка: `GET http://localhost:8000/health`

## Переменные окружения

| Переменная | Назначение |
|------------|------------|
| `SANDBOX_API_KEY` | Токен ArenaGo (обязателен для sandbox) |
| `ALPHAFORGE_MODE` | `sandbox` \| `mock` \| `paper` — если не задан `--mode` в `run_agent.py` |
| `ALPHAFORGE_STAGE` | Стадия хакатона: `stage_1_dev`, `stage_2_autonomous`, `stage_3_review` (перекрывает `competition.yaml`) |
| `ARENAGO_BOT` | Имя бота в ArenaGo (перекрывает `configs/arenago.yaml` → `bot`) |
| `ARENAGO_PORTFOLIO` | Имя портфеля / идентификатор для `/api/positions/{portfolio}` (перекрывает `portfolio` в YAML) |
| `ARENAGO_API_BASE_URL` | Базовый URL API (по умолчанию `https://arenago.ru`) |
| `ALPHAFORGE_DATA_DIR` | Переопределить корень данных (по умолчанию `/data`) |
| `ALPHAFORGE_CONFIG_DIR` | Путь к `configs/` |
| `ALPHAFORGE_ENV_FILE` | Путь к `.env` (по умолчанию `.env`) |

## Чек-лист перед запуском на ArenaGo

1. В личном кабинете ArenaGo: **API Token Generation** → токен в **`SANDBOX_API_KEY`** (GitLab CI/CD variable или секреты деплоя).
2. Имена **`bot`** и **`portfolio`** в `configs/arenago.yaml` совпадают с кабинетом (или задайте **`ARENAGO_BOT`** / **`ARENAGO_PORTFOLIO`**).
3. Для автономной недели: **`ALPHAFORGE_STAGE=stage_2_autonomous`** (или правка `competition.yaml`).
4. Образ собирается из корневого **Dockerfile**; том **`/data`** подключён — чекпоинты и trace переживут редеплой.
5. `python run_agent.py --mode sandbox` или контейнер с **`entrypoint.sh`** `agent` (по умолчанию `sandbox`).

## Что должно появиться в `/data` после работы агента

```text
/data/
  alphaforge.db
  decision_traces/decision_traces.jsonl
  black_box/black_box.jsonl
  state_checkpoints/trading_core_state.json
```

После рестарта контейнера агент подхватит `turnover_state` и счётчики execution safe mode из checkpoint.

## Ограничения сервера (из ТЗ)

- 4 vCPU, 16 GB RAM, 10 GB disk — не тянуть тяжёлые ML-модели в runtime агента.
- Логи и trace ротировать/архивировать при длительном автономном прогоне.

## Проверка перед сдачей

```bash
pip install -r requirements.txt
python -m pytest tests/ -q
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 2 --interval 0
```

Статус кода vs промпт: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).
