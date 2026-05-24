"""Verify ALGOPACK uses apim.moex.com with subscription key (not free ISS-only)."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alphaforge.core.config import load_env_file
from moex_market.algopack_client import AlgopackClient
from moex_market.config import settings
from moex_market.data_provider import build_market_client


def _jwt_payload(token: str) -> dict | None:
    parts = token.split(".")
    if len(parts) < 2:
        return None
    pad = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(pad))
    except (json.JSONDecodeError, ValueError):
        return None


def main() -> int:
    load_env_file(ROOT / ".env")
    key = (settings.algopack_api_key or "").strip()
    if not key:
        print("FAIL: algopack_api_key not set (configs/market_data.yaml or ALGOPACK_API_KEY in .env)")
        return 1

    print("=== Token (JWT claims, no secret printed) ===")
    claims = _jwt_payload(key)
    if claims:
        scope = claims.get("scope", "")
        perms = claims.get("iss_permissions", "")
        exp = claims.get("exp")
        print(f"  scope: {scope}")
        print(f"  iss_permissions: {perms}")
        print(f"  exp (unix): {exp}")
        if "iss_algopack" not in str(scope):
            print("  WARN: scope may not include iss_algopack")
    else:
        print("  (not a JWT or cannot decode — still testing HTTP)")

    print("\n=== Data source selection ===")
    client_auto = build_market_client("auto")
    print(f"  auto -> {type(client_auto).__name__}")
    if not isinstance(client_auto, AlgopackClient):
        print("FAIL: auto did not select AlgopackClient — key may be missing")
        return 1

    print("\n=== Super Candles API (apim.moex.com, Bearer) ===")
    ap = AlgopackClient()
    print(f"  base_url: {ap._base_url}")
    try:
        m = ap.fetch_algopack_metrics("SBER")
        print(f"  SBER tradestats/obstats OK:")
        print(f"    trade_disbalance={m.trade_disbalance}")
        print(f"    buy_value_share={m.buy_value_share}")
        print(f"    ob_imbalance_vol={m.ob_imbalance_vol}")
        print(f"    spread_bbo={m.spread_bbo}")
        if m.trade_disbalance is None and m.ob_imbalance_vol is None:
            print("FAIL: metrics empty — possible no subscription data for today")
            return 1
    except Exception as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}")
        return 1

    print("\n=== Free ISS path (iss.moex.com, no Super Candles) ===")
    import httpx

    url = (
        f"{settings.algopack_base_url.rstrip('/')}/datashop/algopack/eq/tradestats/SBER.json"
        "?date=2020-01-15&latest=1"
    )
    r = httpx.get(url, timeout=20)
    print(f"  without Bearer: HTTP {r.status_code}")
    if r.status_code == 200:
        print("  (public 200 on algopack path would be unusual for paid-only)")

    print("\nOK: ALGOPACK subscription API responds; project uses AlgopackClient + Bearer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
