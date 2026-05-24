# Market (MOEX market data)

Рыночный слой: universe, features, regimes, sector/session/shock.

## Модули

| Файл | Назначение |
|------|------------|
| `universe_scanner.py` | Fixed 20-asset universe |
| `asset_playbooks.py` | Sector playbooks |
| `feature_engine.py` | OHLCV → FeatureSet |
| `regime_detector.py` | Per-symbol + global regime |
| `regime_playbooks.py` | Regime → allowed action |
| `market_map.py` | Cross-section summary |
| `sector_rotation.py` | Sector momentum ranks |
| `session_state.py` | MOEX session state machine |
| `volatility_shock.py` | Volatility shock detector |

## Правила

- Не принимать торговые решения напрямую — только признаки и режимы.
- При нехватке данных — `NO_TRADE` / `NO_DATA`, без выдуманных сигналов.
- Не менять `core/schemas.py` без согласования команды.

## Проверка

```bash
python scripts/run_market_analysis.py
```
