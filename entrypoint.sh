#!/usr/bin/env bash
set -euo pipefail

mkdir -p /data/logs /data/decision_traces /data/black_box /data/reports /data/state_checkpoints

case "${1:-agent}" in
  agent)
    shift || true
    python run_agent.py --mode "${ALPHAFORGE_MODE:-sandbox}" "$@"
    ;;
  api)
    shift || true
    uvicorn alphaforge.api.main:app --host "${ALPHAFORGE_API_HOST:-0.0.0.0}" --port "${ALPHAFORGE_API_PORT:-8000}" "$@"
    ;;
  dashboard)
    shift || true
    streamlit run alphaforge/dashboard/app.py "$@"
    ;;
  smoke)
    shift || true
    python scripts/smoke_test.py "$@"
    ;;
  *)
    exec "$@"
    ;;
esac
