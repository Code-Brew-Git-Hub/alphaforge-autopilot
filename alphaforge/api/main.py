from __future__ import annotations

from fastapi import FastAPI

from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.memory.storage import build_storage

app = FastAPI(title="AlphaForge Autopilot API", version="0.1.0")


def get_storage():
    configs = ConfigLoader().load_all()
    return build_storage(resolve_data_dir(configs))


@app.get("/health")
def health():
    storage = get_storage()
    return {"status": "ok", "db_path": str(storage.db_path)}


@app.get("/agent/status")
def agent_status():
    return get_storage().latest_agent_status() or {"status": "NO_DATA"}


@app.get("/portfolio")
def portfolio():
    return get_storage().fetch_latest_payload("portfolio_snapshots") or {"positions": [], "cash": 0, "total_value": 0}


@app.get("/opportunities")
def opportunities(limit: int = 20):
    return get_storage().fetch_recent_payloads("opportunities", limit=limit)


@app.get("/decisions")
def decisions(limit: int = 50):
    return get_storage().fetch_recent_payloads("decisions", limit=limit)


@app.get("/risk")
def risk(limit: int = 20):
    return get_storage().fetch_recent_payloads("risk_reports", limit=limit)


@app.get("/competition")
def competition():
    status = get_storage().latest_agent_status() or {}
    latest_decision = get_storage().fetch_latest_payload("decisions") or {}
    return {"agent_status": status, "latest_decision": latest_decision}
