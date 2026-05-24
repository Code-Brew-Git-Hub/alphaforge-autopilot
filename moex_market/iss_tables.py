from __future__ import annotations

from typing import Any


def parse_iss_table(payload: dict[str, Any], *keys: str) -> list[dict[str, Any]]:
    """Parse MOEX ISS JSON block(s) with columns/data into row dicts."""
    block: Any = payload
    for key in keys:
        if isinstance(block, dict) and key in block:
            block = block[key]
    if isinstance(block, dict) and "columns" in block:
        columns = block.get("columns", [])
        data = block.get("data", [])
        return [dict(zip(columns, row, strict=False)) for row in data]
    return []
