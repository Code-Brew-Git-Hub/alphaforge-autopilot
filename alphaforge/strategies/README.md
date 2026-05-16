# Strategies

Зона роли 2. Здесь находятся торговые стратегии и слой голосования: Momentum, Breakout, Pullback, Mean Reversion, Defensive Exit, Strategy Council, Arena, Health Score и Quarantine.

## Главные правила

- Не делать одну “магическую” стратегию.
- Каждая стратегия возвращает объяснимый StrategySignal.
- CouncilDecision должен показывать confidence, conflict level и главную причину решения.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
