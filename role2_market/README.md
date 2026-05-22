# role2_market

Конвейер Role 2: рыночные данные (ISS / ALGOPACK) → opportunities → strategy plan → JSON в `bus/`.

Основной торговый контур хакатона — **`alphaforge/`** (`AgentLoop`, `role2_pipeline.py`). Этот пакет — автономный CLI и источник ALGOPACK-метрик.

## Структура

| Модуль | Назначение |
|--------|------------|
| `universe.py` | 20 тикеров из `configs/universe.yaml` |
| `data_provider.py` | `auto` / `iss` / `algopack` |
| `moex_client.py` | Публичный ISS (свечи, last) |
| `algopack_client.py` | Super Candles (tradestats, obstats) |
| `market_analyzer.py` | Снимки по universe |
| `pipeline.py` | `Role2BusPipeline` — публикация в `bus/` (alias `Role2Pipeline`) |

## Запуск

```bash
# ALGOPACK при algopack_api_key в configs/role2.yaml (или ALGOPACK_API_KEY в .env)
python -m role2_market --universe SBER GAZP LKOH --print

python -m role2_market --data-source iss --universe SBER
```

См. [docs/ALGOPACK.md](../docs/ALGOPACK.md).

## Интеграция с alphaforge

Автономный агент (`run_agent.py`) каждый цикл вызывает **`alphaforge.role2_pipeline.Role2Pipeline`** и пишет snapshot в `{ALPHAFORGE_DATA_DIR}/bus/`.

```bash
python scripts/run_role2_cycle.py   # одиночный прогон Role2
python run_agent.py --mode sandbox  # полный цикл с Role2 внутри
```
