# AI

Зона роли 3. Здесь LLM-слой: provider router, Polza/OpenRouter client, budget guard, prompt templates, JSON validator, fallback, reflection и mistake detector.

## Главные правила

- LLM не торгует напрямую.
- LLM не считает position size и не обходит Risk Firewall.
- Если LLM недоступна — deterministic fallback, агент продолжает работу.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
