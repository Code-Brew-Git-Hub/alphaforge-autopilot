from __future__ import annotations

import pytest

from role2_market.algopack_client import AlgopackClient, _buy_value_share
from role2_market.data_provider import build_market_client
from role2_market.moex_client import MoexIssClient


def _iss_block(rows: list[dict]) -> dict:
    columns = list(rows[0].keys()) if rows else []
    return {"data": {"columns": columns, "data": [[row[c] for c in columns] for row in rows]}}  # ALGOPACK nested block


def test_build_market_client_iss():
    client = build_market_client("iss")
    assert isinstance(client, MoexIssClient)


def test_buy_value_share():
    assert _buy_value_share({"val_b": 600, "val_s": 400}) == pytest.approx(0.6)


def test_algopack_client_parses_super_candles():
    tradestats = _iss_block([{"secid": "SBER", "disb": 0.2, "val_b": 600, "val_s": 400}])
    obstats = _iss_block([{"secid": "SBER", "imbalance_vol_bbo": 0.11, "spread_bbo": 0.04}])

    client = AlgopackClient(api_key="test-key", base_url="https://apim.test/iss")

    def fake_get(path: str, params=None):
        if "tradestats" in path:
            return tradestats
        if "obstats" in path:
            return obstats
        raise AssertionError(path)

    client._get = fake_get  # type: ignore[method-assign]

    metrics = client.fetch_algopack_metrics("SBER")
    assert metrics.trade_disbalance == pytest.approx(0.2)
    assert metrics.buy_value_share == pytest.approx(0.6)
    assert metrics.ob_imbalance_vol == pytest.approx(0.11)
    assert metrics.spread_bbo == pytest.approx(0.04)


def test_algopack_client_requires_api_key(monkeypatch):
    from role2_market.config import Role2Settings

    monkeypatch.setattr(
        "role2_market.algopack_client.settings",
        Role2Settings(algopack_api_key=None, _env_file=None),
    )
    with pytest.raises(ValueError, match="API key"):
        AlgopackClient(api_key="")
