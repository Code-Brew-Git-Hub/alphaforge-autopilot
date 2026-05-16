# Market

Зона роли 2. Здесь живёт рыночная логика: universe scanner, asset playbooks, market data, feature engine, режимы рынка, секторы, торговая сессия и volatility/news risk.

## Главные правила

- Не принимать торговые решения напрямую.
- На выходе должны быть рыночные признаки и режимы для opportunities/strategies.
- Если данных мало — честно возвращать слабый/NO_DATA статус, а не выдумывать сигнал.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
