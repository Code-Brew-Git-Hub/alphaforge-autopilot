# ALGOPACK (MOEX market data)

[ALGOPACK](https://moexalgo.github.io/) — расширенные рыночные данные MOEX (Super Candles, стакан, FUTOI, HI2 и др.). Для хакатона доступ выдают по письму на `algopack@moex.com` (см. `docs/Full_description_of_the_competition_task.md`).

## Настройка

1. Получите API key в [личном кабинете data.moex.com](https://data.moex.com/personal-account).
2. Укажите ключ в **`configs/market_data.yaml`** → `algopack_api_key` (если нет GitLab CI/CD variables; ключ попадёт в репозиторий при push).
3. Локально можно задать **`ALGOPACK_API_KEY`** в `.env` — env переопределяет YAML.

Источник данных: `configs/market_data.yaml` → `data_source: auto` (или CLI `--data-source`, env `MOEX_MARKET_DATA_SOURCE`).

При `auto` проект использует ALGOPACK, если ключ задан, иначе публичный ISS.

## MOEX market data pipeline

```bash
# С ключом в .env — Super Candles + свечи через apim.moex.com
python -m moex_market --universe SBER GAZP LKOH --print

# Явно указать источник
python -m moex_market --data-source algopack --universe SBER
python -m moex_market --data-source iss --universe SBER
```

В `bus/moex_market_state_*.json` появится блок `algopack` у каждого тикера: `trade_disbalance`, `buy_value_share`, `ob_imbalance_vol`, `spread_bbo`. Opportunity engine слегка усиливает score, если дисбаланс сделок согласован с трендом.

## Код

| Модуль | Назначение |
|--------|------------|
| `moex_market/algopack_client.py` | HTTP + Bearer, tradestats / obstats |
| `moex_market/data_provider.py` | Фабрика `build_market_client()` |
| `moex_market/moex_client.py` | ISS свечи и last (с опциональным Bearer) |
| `alphaforge/market/external_candles.py` | Подмешивает ISS-свечи в `MarketSnapshot` агента (sandbox) |

## Агент (`run_agent.py`)

После `ArenaGoBroker.get_market_data()` вызывается `enrich_snapshot_with_iss_candles()`: для тикеров с &lt; 6 барами подтягивается до 60 дневных свечей ISS (`AlgopackClient.fetch_candles` → публичный ISS). `latest_prices` с ArenaGo сохраняются. Super Candles (tradestats/obstats) по-прежнему идут в LLM через `algopack_feed.py`.

Официальная Python-библиотека `moexalgo` требует Python 3.12+; в Docker (3.11) используется тонкий httpx-клиент с теми же endpoint'ами.
