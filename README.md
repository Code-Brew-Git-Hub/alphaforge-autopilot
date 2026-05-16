# AlphaForge Autopilot

Autonomous ArenaGo trading agent for MOEX AI Hackathon.

This repository is the **shared base scaffold** before role-based development starts. It already contains:

- strict Pydantic schemas;
- configs-first project setup;
- `/data`-ready storage with local fallback;
- `BrokerAdapter` abstraction;
- working `MockBroker`;
- minimal autonomous `AgentLoop`;
- SQLite + JSONL persistence;
- Decision Trace / Trade Black Box writer;
- FastAPI read API;
- Streamlit dashboard skeleton;
- smoke test;
- Dockerfile / entrypoint.

## Competition principles

- Main deployment target: ArenaGo sandbox.
- Persistent state must be stored in `/data` in production.
- No remote portfolio control during autonomous stage.
- LLM must not be in the critical trading path.
- Every decision must be reproducible through Decision Trace.
- Broker API details must stay inside broker adapters.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 3
uvicorn alphaforge.api.main:app --reload
streamlit run alphaforge/dashboard/app.py
```

## Main commands

```bash
python run_agent.py --mode mock
python run_agent.py --mode paper
python run_agent.py --mode sandbox
python run_paper.py
python run_backtest.py
python scripts/smoke_test.py
```

## Environment variables

Copy `.env.example` and adjust:

```bash
cp .env.example .env
```

In production the hackathon will inject `SANDBOX_API_KEY`.

## Development rule

Do not start role-specific implementation until these commands work:

```bash
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 1
```
