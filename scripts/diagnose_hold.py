"""One agent cycle with a verbose HOLD / BUY breakdown (mock, paper, or sandbox)."""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from alphaforge.brokers.factory import build_broker, resolve_competition_stage, resolve_run_mode
from alphaforge.core.agent_loop import AgentLoop, AgentLoopConfig
from alphaforge.core.config import ConfigLoader, load_env_file, resolve_data_dir
from alphaforge.core.logger import setup_logging
from alphaforge.core.schemas import TradeAction
from alphaforge.memory.storage import build_storage

_log = logging.getLogger("diagnose_hold")


def _summarize_opportunities(opportunities: list) -> dict:
    buy = [o for o in opportunities if o.action_candidate == TradeAction.BUY and not o.blocked]
    hold = [o for o in opportunities if o.action_candidate == TradeAction.HOLD and not o.blocked]
    blocked = [o for o in opportunities if o.blocked]
    return {
        "total_scored": len(opportunities),
        "buy_candidates": len(buy),
        "hold_unblocked": len(hold),
        "blocked": len(blocked),
        "top_buy": [
            {
                "symbol": o.symbol,
                "alpha": o.alpha_score,
                "preservation": o.capital_preservation_score,
                "risk_reward": o.risk_reward,
                "flags": o.risk_flags[:4],
            }
            for o in sorted(buy, key=lambda x: x.alpha_score, reverse=True)[:5]
        ],
        "top_blocked": [
            {
                "symbol": o.symbol,
                "alpha": o.alpha_score,
                "flags": o.risk_flags[:4],
            }
            for o in sorted(blocked, key=lambda x: x.alpha_score, reverse=True)[:5]
        ],
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Diagnose why agent returns HOLD")
    parser.add_argument("--mode", choices=["mock", "paper", "sandbox"], default="sandbox")
    args = parser.parse_args()

    load_env_file()
    configs = ConfigLoader().load_all()
    mode = resolve_run_mode(args.mode, configs)
    if mode == "sandbox" and not os.getenv("SANDBOX_API_KEY"):
        raise SystemExit("SANDBOX_API_KEY missing — copy .env.example to .env and set the key.")

    setup_logging("INFO")
    data_dir = resolve_data_dir(configs)
    os.environ.setdefault("ALPHAFORGE_DATA_DIR", str(data_dir))
    storage = build_storage(data_dir)
    broker = build_broker(mode, configs)
    stage = resolve_competition_stage(configs)
    app = configs.get("app", {})
    cfg = AgentLoopConfig(
        mode=mode,
        stage=stage,
        cycle_interval_seconds=0,
        max_cycles=1,
        base_position_fraction=configs.get("portfolio", {}).get("base_position_fraction", 0.10),
        max_position_size=configs.get("risk_constitution", {}).get("max_position_size", 0.20),
        max_total_exposure=configs.get("risk_constitution", {}).get("max_total_exposure", 0.85),
        min_reward_risk=configs.get("risk_constitution", {}).get("min_reward_risk", 1.25),
        turnover_target_rub=configs.get("competition", {}).get("turnover_target_rub", 10_000_000),
    )
    llm_router = AgentLoop.build_llm_router_from_configs(configs)
    loop = AgentLoop(
        broker=broker,
        storage=storage,
        config=cfg,
        configs=configs,
        llm_router=llm_router,
    )
    loop.config.max_cycles = 1

    print(f"\n=== diagnose_hold mode={mode} stage={stage} data_dir={data_dir} ===\n")
    trace = loop.run_cycle()

    opp_summary = _summarize_opportunities(trace.top_opportunities)
    print("--- opportunities (top 5 in trace; radar ranks top 10) ---")
    print(json.dumps(opp_summary, ensure_ascii=False, indent=2))

    print("\n--- strategy council (top 5) ---")
    for d in trace.strategy_votes:
        print(f"  {d.symbol}: {d.final_action} conf={d.confidence} conflict={d.conflict_level}")
        print(f"    {d.reason[:200]}")

    td = trace.trade_decision
    rr = trace.risk_report
    print("\n--- trade decision ---")
    print(f"  action={td.action} symbol={td.symbol} qty={td.quantity}")
    print(f"  reason={td.reason}")
    print(f"  risk approved={rr.approved} mode={rr.risk_mode} checks={rr.checks}")
    if rr.reasons:
        print(f"  risk reasons={rr.reasons}")

    llm = trace.llm_result
    if llm:
        print("\n--- LLM ---")
        print(f"  success={llm.success} fallback={llm.fallback_used} provider={llm.provider}")
        if llm.error:
            print(f"  error={llm.error}")
        if llm.content:
            print(f"  content={llm.content[:500]}")

    order = trace.order_result
    print("\n--- order execution ---")
    if order is None:
        print("  (no order submitted — risk not approved, HOLD, or zero quantity)")
    else:
        print(f"  status={order.status} side={order.side} symbol={order.symbol}")
        print(f"  requested={order.requested_quantity} filled={order.filled_quantity}")
        if order.message:
            print(f"  message={order.message}")

    if trace.market_snapshot and getattr(trace.market_snapshot, "source", None):
        print(f"\n--- market source: {trace.market_snapshot.source} ---")


if __name__ == "__main__":
    main()
