# AlphaForge Autopilot

**English** · [Русский](README.ru.md) · [Code&Brew](https://github.com/Code-Brew-Git-Hub) · [Architecture](docs/ARCHITECTURE.md) · [Demo guide](docs/DEMO_SCRIPT.md)

A Python prototype of an autonomous trading agent built for the **MOEX AI Hackathon** on ArenaGo. The agent reads market data, compares instruments, checks portfolio constraints and passes decisions to a broker adapter.

Each cycle produces a `DecisionTrace` record that documents how the agent reached its decision. An algorithmic fallback can keep the agent running when the language model is unavailable.

## Run one test cycle

From the repository root, run these commands in PowerShell with Python 3.10 or later. This check does not require an ArenaGo key.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/smoke_test.py
& $py -m pytest -q tests
```

The [smoke test](scripts/smoke_test.py) runs MockBroker with temporary storage. It checks the cycle ID, saved agent status and decision log. Look for `SMOKE TEST PASSED`. Without `POLZA_API_KEY`, the agent may log fallback warnings.

## Broker modes

| Mode | Purpose |
| --- | --- |
| [mock](alphaforge/brokers/mock.py) | Local checks with a simulated broker |
| [paper](alphaforge/brokers/paper.py) | Simulated execution without sending orders to ArenaGo |
| [sandbox](alphaforge/brokers/arenago.py) | ArenaGo competition environment. Requires `SANDBOX_API_KEY`. |

Select `mock` explicitly for three local cycles. Run the FastAPI service and Streamlit dashboard in separate terminals using the same environment.

```sh
python run_agent.py --mode mock --cycles 3 --interval 0
python -m uvicorn alphaforge.api.main:app --host 127.0.0.1 --port 8000
python run_dashboard.py
```

API health check · [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

## Code and documentation

- [Agent loop](alphaforge/core/agent_loop.py) · [Decision engine](alphaforge/core/trade_decision_engine.py) · [Execution](alphaforge/execution/engine.py)
- [Pydantic schemas](alphaforge/core/schemas.py) · [Modules](docs/MODULES.md) · [Reproducibility](docs/REPRODUCIBILITY.md)
- [MOEX ALGOPACK](docs/ALGOPACK.md) · [ArenaGo API](docs/API-Methods.md) · [Deployment](docs/DEPLOYMENT.md)
- [Hackathon rules](docs/RULE_COMPLIANCE.md) · [Implementation status](docs/IMPLEMENTATION_STATUS.md) · [Environment template](.env.example)

Keep keys in a local `.env` file or environment variables. Do not commit credentials.

## Git contributors

[Dmitry Maksim](https://github.com/trydov1k) · [Dmitry Aksenov](https://github.com/MATFIX-coder) · [Alexander Zolotukhin](https://github.com/Alexandr2807)
