# Portfolio

Зона роли 3. Здесь агент управляет капиталом: Portfolio Brain, Position Sizing, Adaptive Capital Allocation, Opportunity Rotation, What-If, Correlation Guard и Portfolio Heat.

## Главные правила

- Не открывать сделки без Risk Firewall.
- Размер позиции должен учитывать cash, confidence, риск, волатильность и лимиты.
- Логика портфеля работает на уровне всего портфеля, а не одной сделки.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
