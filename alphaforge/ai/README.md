# AI

LLM-слой: provider router, Polza/OpenRouter, budget guard (`/v1/balance`), переключение на запасную модель при низком остатке Polza (`low_balance_llm` в `ai.yaml`), промпты, JSON validator, fallback.

## Торговое решение

При `configs/ai.yaml` → `enabled: true` и `controls_trading: true` (по умолчанию) каждый цикл:

1. Алгоритмы (Market analysis, council, Portfolio Brain) собирают контекст в JSON (`context_builder.py`).
2. `LLMTradingAdvisor` запрашивает у модели `action` / `symbol` / `quantity` / `reason`.
3. `RiskFirewall` обязательно проверяет решение; при отказе — HOLD.
4. При ошибке LLM или парсинга — детерминированный fallback (`_decide_trade_algorithmic`).

Пост-фактум `AIAnalyst.explain_decision` вызывается только если LLM не управляет торговлей (`controls_trading: false`).

## Правила

- LLM не обходит Risk Firewall и лимиты ArenaGo.
- Если LLM недоступна — агент продолжает на алгоритмах.
