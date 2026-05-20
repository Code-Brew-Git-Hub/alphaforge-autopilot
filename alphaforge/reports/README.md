# Reports

Зона роли 4. Здесь генерация отчётов для команды и экспертов: итоговый отчёт, risk summary, model usage report, decision trace sample и expert pack.

## Главные правила

- Отчёты нужны для экспертных 30 баллов.
- Писать просто и понятно, чтобы проверяющий быстро понял архитектуру.
- Данные брать из storage/logs, не из trading core напрямую.

## Как работать с этой папкой

- Не менять `core/schemas.py` без согласования.
- Не ломать `python run_agent.py --mode mock --cycles 1 --interval 0`.
- Все важные решения/состояния должны попадать в Decision Trace, logs, API или dashboard.
- Делать простую рабочую реализацию лучше, чем красивую, но оторванную от pipeline.
