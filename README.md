# MOEX-hack

Мульти-агентная система для хакатона MOEX. Репозиторий разделён по ролям команды.

## Роль 2 (реализовано)

**Market / Opportunities / Strategies** — модуль `role2_market/`:

- загрузка данных с MOEX ISS;
- расчёт рыночных метрик по universe;
- детекция возможностей;
- план стратегий в `bus/` для Risk / Execution.

Подробности: [role2_market/README.md](role2_market/README.md)

## Быстрый старт

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
python examples/run_role2_offline.py
python -m role2_market.cli --input bus/role2_input.example.json --print
```

## Тесты

```bash
pip install pytest
pytest tests/ -q
```

## Структура

```
MOEX-hack/
├── bus/                 # JSON-шина между агентами
├── contracts/           # JSON Schema контрактов
├── role2_market/        # Роль 2
├── tests/
└── examples/
```

## Синхронизация с GitHub

Репозиторий `Code-Brew-Git-Hub/MOEX-hack` на момент разработки недоступен публично (404). После создания/открытия репозитория:

```bash
git remote add origin https://github.com/Code-Brew-Git-Hub/MOEX-hack.git
git add .
git commit -m "Add Role 2 market opportunities strategies module"
git push -u origin main
```
