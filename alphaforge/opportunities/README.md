# Opportunities

Зона роли 2. Здесь агент ищет и ранжирует торговые возможности: Opportunity Radar, Ranking, Alpha Score, Capital Preservation Score, фильтры плохих входов и Trade Thesis.

## Главные правила

- Каждая opportunity должна иметь score, reasons, risk flags и понятную гипотезу.
- Мусорные входы лучше отклонить, чем протащить в portfolio/risk.
- Выходные данные должны стыковаться со Strategy Council и Portfolio Brain.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
