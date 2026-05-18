# Execution

Зона роли 1. Здесь исполнение сделок: OrderRequest, Execution Engine, Order Tracker, Partial Fill Handler, Order Quality Analyzer и Position Manager.

## Главные правила

- Все заявки проходят через BrokerAdapter.
- Ошибки API не должны ронять агента.
- Execution не принимает торговое решение сам, а исполняет проверенный TradeDecision.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
