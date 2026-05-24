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

## Секреты (`.env` / GitLab)

| Переменная | Назначение |
|------------|------------|
| `SANDBOX_API_KEY` | Токен ArenaGo (обязателен для sandbox) |
| `POLZA_API_KEY` | Ключ polza.ai (если `configs/ai.yaml` → `enabled: true`) |
| `POLZA_MODEL` | Модель polza (пусто → `model` из `configs/ai.yaml`) |
| `ALGOPACK_API_KEY` | MOEX ALGOPACK (опционально; иначе `algopack_api_key` в `configs/market_data.yaml`) |

Файл `.env` — только эти ключи (см. `.env.example`). Не коммитить.

## Настройки (`configs/*.yaml`)

| Файл | Примеры полей |
|------|----------------|
| `app.yaml` | `mode`, `cycle_interval_seconds`, `storage_root` |
| `competition.yaml` | `stage`, `storage_root` (`/data` в Docker) |
| `arenago.yaml` | `bot`, `portfolio`, `api_base_url` |
| `ai.yaml` | `enabled`, `provider`, `model`, таймауты |
| `market_data.yaml` | `data_source`, `algopack_api_key` (если нет GitLab variable) |
| `api.yaml` | `host`, `port` (деплой: также `ALPHAFORGE_API_*` в Docker ENV) |
| `dashboard.yaml` | `api_url` для Streamlit |

Для деплоя без правки YAML допустимы переменные окружения (`ALPHAFORGE_MODE`, `ALPHAFORGE_STAGE`, `ARENAGO_*`, …) — в GitLab CI/CD, не в `.env`.

## Чек-лист перед запуском на ArenaGo

1. В личном кабинете ArenaGo: **API Token Generation** → токен в **`SANDBOX_API_KEY`** (GitLab CI/CD variable или `.env` локально).
2. Имена **`bot`** и **`portfolio`** в `configs/arenago.yaml` совпадают с кабинетом.
3. Для автономной недели: в `configs/competition.yaml` → **`stage: stage_2_autonomous`**.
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
