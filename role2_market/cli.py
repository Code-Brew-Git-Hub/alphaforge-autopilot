from __future__ import annotations

import argparse
import json
from pathlib import Path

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
    args = parser.parse_args()

    role_input = Role2Input()
    if args.input and args.input.exists():
        role_input = Role2Pipeline.load_input(args.input)
    if args.universe:
        role_input.universe = args.universe
    if args.run_id:
        role_input.run_id = args.run_id

    plan = Role2Pipeline().run(role_input)
    if args.print_json:
        print(json.dumps(plan.model_dump(mode="json"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
