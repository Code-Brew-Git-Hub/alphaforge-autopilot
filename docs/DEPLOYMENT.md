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
| `ALPHAFORGE_DATA_DIR` | Переопределить корень данных (по умолчанию `/data`) |
| `ALPHAFORGE_CONFIG_DIR` | Путь к `configs/` |
| `ALPHAFORGE_ENV_FILE` | Путь к `.env` (по умолчанию `.env`) |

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
