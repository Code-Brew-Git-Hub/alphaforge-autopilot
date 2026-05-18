# Ops

Зона роли 1. Здесь устойчивость агента: heartbeat, recovery manager, state checkpoints, portfolio reconciliation и log rotation.

## Главные правила

- Агент должен переживать перезапуск.
- Состояние хранить в /data.
- При старте сверять локальное состояние с текущим портфелем брокера.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
