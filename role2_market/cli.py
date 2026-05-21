from __future__ import annotations

import argparse
import json
from pathlib import Path

from role2_market.market_analyzer import MarketAnalyzer
from role2_market.models import Role2Input
from role2_market.pipeline import Role2Pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Role 2: Market / Opportunities / Strategies")
    parser.add_argument(
        "--input",
        type=Path,
        help="Optional JSON input (bus/role2_input.json or custom path)",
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

    role_input = Role2Input()
    if args.input and args.input.exists():
        role_input = Role2Pipeline.load_input(args.input)
    if args.universe:
        role_input.universe = args.universe
    if args.run_id:
        role_input.run_id = args.run_id

    analyzer = MarketAnalyzer(data_source=args.data_source) if args.data_source else None
    pipeline = Role2Pipeline(analyzer=analyzer) if analyzer else Role2Pipeline()
    plan = pipeline.run(role_input)
    if args.print_json:
        print(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
