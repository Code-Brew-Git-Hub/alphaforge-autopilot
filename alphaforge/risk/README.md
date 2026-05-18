# Risk

Зона роли 3. Здесь защита капитала: Risk Constitution, Risk Firewall, Overtrading Guard, Drawdown Governor, Emergency Captain, Kill Switch, Profit Lock и Signal Decay.

## Главные правила

- Каждая сделка должна проходить риск-проверку.
- При сомнительных данных лучше заблокировать сделку или снизить риск.
- Risk layer не должен зависеть от LLM.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
