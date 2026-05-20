from __future__ import annotations

import pandas as pd
import streamlit as st

from alphaforge.core.config import ConfigLoader, resolve_data_dir
from alphaforge.memory.storage import build_storage

st.set_page_config(page_title="AlphaForge Autopilot", layout="wide")


def storage():
    configs = ConfigLoader().load_all()
    return build_storage(resolve_data_dir(configs))


store = storage()
status = store.latest_agent_status() or {"status": "NO_DATA", "mode": "unknown"}
portfolio = store.fetch_latest_payload("portfolio_snapshots") or {"cash": 0, "total_value": 0, "positions": []}
decisions = store.fetch_recent_payloads("decisions", 20)
opportunities_batches = store.fetch_recent_payloads("opportunities", 1)
risk_reports = store.fetch_recent_payloads("risk_reports", 10)
orders = store.fetch_recent_payloads("orders", 10)

st.title("AlphaForge Autopilot")
st.caption("Autonomous ArenaGo trading agent — base scaffold")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Agent", status.get("status", "NO_DATA"))
col2.metric("Mode", status.get("mode", "unknown"))
col3.metric("Portfolio Value", f"{portfolio.get('total_value', 0):,.2f} ₽")
col4.metric("Cash", f"{portfolio.get('cash', 0):,.2f} ₽")

st.divider()

left, right = st.columns([2, 1])
with left:
    st.subheader("Latest Opportunities")
    latest_opportunities = []
    if opportunities_batches:
        latest_opportunities = opportunities_batches[0] if isinstance(opportunities_batches[0], list) else []
    if latest_opportunities:
        st.dataframe(pd.DataFrame(latest_opportunities)[["symbol", "action_candidate", "alpha_score", "capital_preservation_score", "risk_reward", "blocked"]], use_container_width=True)
    else:
        st.info("No opportunities yet. Run `python run_agent.py --mode mock --cycles 1`.")

with right:
    st.subheader("Latest Risk")
    if risk_reports:
        latest_risk = risk_reports[0]
        st.json(latest_risk)
    else:
        st.info("No risk reports yet.")

st.subheader("Portfolio Positions")
positions = portfolio.get("positions", [])
if positions:
    st.dataframe(pd.DataFrame(positions), use_container_width=True)
else:
    st.info("No open positions yet.")

st.subheader("Decision History")
if decisions:
    st.dataframe(pd.DataFrame(decisions), use_container_width=True)
else:
    st.info("No decisions yet.")

st.subheader("Recent Orders")
if orders:
    st.dataframe(pd.DataFrame(orders), use_container_width=True)
else:
    st.info("No orders yet.")
