"""Example: run Role 2 pipeline with default MOEX TQBR universe."""

from role2_market.pipeline import Role2Pipeline

if __name__ == "__main__":
    plan = Role2Pipeline().run()
    print(f"Run complete. Assignments: {len(plan.assignments)}")
    for item in plan.assignments:
        print(f"- {item.secid}: {item.strategy_id.value} {item.side.value} w={item.weight}")
