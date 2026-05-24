# moex_market

Конвейер MOEX market data: рыночные данные (ISS / ALGOPACK) → opportunities → strategy plan → JSON в `bus/`.

Основной торговый контур хакатона — **`alphaforge/`** (`AgentLoop`, `market_analysis_pipeline.py`). Этот пакет — автономный CLI и источник ALGOPACK-метрик.

## Структура

| Модуль | Назначение |
|--------|------------|
| `universe.py` | 20 тикеров из `configs/universe.yaml` |
| `data_provider.py` | `auto` / `iss` / `algopack` |
| `moex_client.py` | Публичный ISS (свечи, last) |
| `algopack_client.py` | Super Candles (tradestats, obstats) |
| `market_analyzer.py` | Снимки по universe |
| `pipeline.py` | `MoexBusPipeline` — публикация в `bus/` |

## Запуск

```bash
# ALGOPACK при algopack_api_key в configs/market_data.yaml (или ALGOPACK_API_KEY в .env)
python -m moex_market --universe SBER GAZP LKOH --print

python -m moex_market --data-source iss --universe SBER
```

См. [docs/ALGOPACK.md](../docs/ALGOPACK.md).

## Интеграция с alphaforge

Автономный агент (`run_agent.py`) каждый цикл вызывает **`alphaforge.market_analysis_pipeline.MarketAnalysisPipeline`** и пишет snapshot в `{ALPHAFORGE_DATA_DIR}/bus/`.

```bash
python scripts/run_market_analysis.py   # одиночный прогон Market analysis
python run_agent.py --mode sandbox  # полный цикл с Market analysis внутри
```
