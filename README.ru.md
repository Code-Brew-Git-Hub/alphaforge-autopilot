# AlphaForge Autopilot

[English](README.md) · **Русский** · [Code&Brew](https://github.com/Code-Brew-Git-Hub) · [Архитектура](docs/ARCHITECTURE.md) · [Демонстрация](docs/DEMO_SCRIPT.md)

Прототип автономного торгового агента на Python для **MOEX AI Hackathon** на платформе ArenaGo. Агент получает рыночные данные, сравнивает доступные инструменты, проверяет ограничения портфеля и передаёт решение адаптеру брокера.

Каждый цикл оставляет запись `DecisionTrace`. По ней можно проследить, как агент пришёл к решению. Если языковая модель недоступна, агент может продолжить работу с резервным алгоритмом.

## Проверка за один цикл

Из корня проекта в PowerShell с Python 3.10 или новее выполните команды ниже. Для этой проверки не нужен ключ ArenaGo.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/smoke_test.py
& $py -m pytest -q tests
```

[Пробный запуск](scripts/smoke_test.py) использует MockBroker и временный каталог. Он проверяет идентификатор цикла, состояние агента и создание журнала решений. Ожидаемый результат — `SMOKE TEST PASSED`. Без `POLZA_API_KEY` возможны предупреждения о переходе на резервный алгоритм.

## Режимы работы

| Режим | Назначение |
| --- | --- |
| [mock](alphaforge/brokers/mock.py) | Локальные проверки с имитатором брокера |
| [paper](alphaforge/brokers/paper.py) | Моделирование операций без отправки заявок в ArenaGo |
| [sandbox](alphaforge/brokers/arenago.py) | Интеграция с конкурсной средой ArenaGo. Нужен `SANDBOX_API_KEY`. |

Для трёх локальных циклов явно укажите `mock`. В отдельных терминалах с тем же окружением можно запустить API на FastAPI и панель Streamlit.

```sh
python run_agent.py --mode mock --cycles 3 --interval 0
python -m uvicorn alphaforge.api.main:app --host 127.0.0.1 --port 8000
python run_dashboard.py
```

Проверка API · [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

## Код и документация

- [Цикл агента](alphaforge/core/agent_loop.py) · [Принятие решений](alphaforge/core/trade_decision_engine.py) · [Исполнение](alphaforge/execution/engine.py)
- [Контракты Pydantic](alphaforge/core/schemas.py) · [Модули](docs/MODULES.md) · [Воспроизводимость](docs/REPRODUCIBILITY.md)
- [MOEX ALGOPACK](docs/ALGOPACK.md) · [ArenaGo API](docs/API-Methods.md) · [Развёртывание](docs/DEPLOYMENT.md)
- [Правила хакатона](docs/RULE_COMPLIANCE.md) · [Статус реализации](docs/IMPLEMENTATION_STATUS.md) · [Пример настроек](.env.example)

Храните ключи в локальном `.env` или переменных окружения. Не добавляйте их в Git.

## Авторы коммитов

[Дмитрий Максим](https://github.com/trydov1k) · [Дмитрий Аксенов](https://github.com/MATFIX-coder) · [Александр Золотухин](https://github.com/Alexandr2807)
