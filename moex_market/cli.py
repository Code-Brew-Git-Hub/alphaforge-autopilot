from __future__ import annotations

import argparse
import json
from pathlib import Path

from moex_market.market_analyzer import MarketAnalyzer
from moex_market.models import MarketRunInput
from moex_market.pipeline import MoexBusPipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="MOEX market data: Market / Opportunities / Strategies")
    parser.add_argument(
        "--input",
        type=Path,
        help="Optional JSON input (bus/market_run_input.json or custom path)",
    )
    parser.add_argument(
        "--universe",
        nargs="+",
        help="Override ticker universe, e.g. --universe SBER GAZP LKOH",
    )
    parser.add_argument("--run-id", help="Stable run id for bus filenames")
    parser.add_argument(
        "--print",
        action="store_true",
        dest="print_json",
        help="Print strategy plan JSON to stdout",
    )
    parser.add_argument(
        "--data-source",
        choices=["auto", "iss", "algopack"],
        default=None,
        help="Market data backend: auto (ALGOPACK if API key set), iss, or algopack",
    )
    args = parser.parse_args()

    role_input = MarketRunInput()
    if args.input and args.input.exists():
        role_input = MoexBusPipeline.load_input(args.input)
    if args.universe:
        role_input.universe = args.universe
    if args.run_id:
        role_input.run_id = args.run_id

    analyzer = MarketAnalyzer(data_source=args.data_source) if args.data_source else None
    pipeline = MoexBusPipeline(analyzer=analyzer) if analyzer else MoexBusPipeline()
    plan = pipeline.run(role_input)
    if args.print_json:
        print(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
