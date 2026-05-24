from __future__ import annotations

import logging

import pytest

from moex_market.algopack_client import AlgopackClient, _buy_value_share
from moex_market.data_provider import build_market_client
from moex_market.moex_client import MoexIssClient


def _iss_block(rows: list[dict]) -> dict:
    columns = list(rows[0].keys()) if rows else []
    return {"data": {"columns": columns, "data": [[row[c] for c in columns] for row in rows]}}  # ALGOPACK nested block


def test_build_market_client_iss():
    client = build_market_client("iss")
    assert isinstance(client, MoexIssClient)


def test_build_market_client_auto_warns_without_algopack_key(monkeypatch, caplog):
    import moex_market.data_provider as dp
    from moex_market.config import MoexMarketSettings

    monkeypatch.setattr(dp, "_warned_iss_fallback", False)
    monkeypatch.setattr(
        "moex_market.data_provider.settings",
        MoexMarketSettings(data_source="auto", algopack_api_key=None, _env_file=None),
    )
    with caplog.at_level(logging.WARNING, logger="moex_market.data_provider"):
        client = build_market_client("auto")
    assert isinstance(client, MoexIssClient)
    assert "ALGOPACK API key is not set" in caplog.text
    assert "free public MOEX ISS" in caplog.text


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


def test_market_data_yaml_overrides(tmp_path, monkeypatch):
    from moex_market.config import market_data_yaml_overrides

    monkeypatch.setenv("ALPHAFORGE_CONFIG_DIR", str(tmp_path))
    (tmp_path / "market_data.yaml").write_text(
        "data_source: iss\nalgopack_api_key: yaml-key\n",
        encoding="utf-8",
    )
    assert market_data_yaml_overrides() == {"data_source": "iss", "algopack_api_key": "yaml-key"}


def test_env_overrides_market_data_yaml_key(tmp_path, monkeypatch):
    from moex_market.config import MoexMarketSettings, market_data_yaml_overrides

    monkeypatch.setenv("ALPHAFORGE_CONFIG_DIR", str(tmp_path))
    (tmp_path / "market_data.yaml").write_text("algopack_api_key: yaml-key\n", encoding="utf-8")
    monkeypatch.setenv("ALGOPACK_API_KEY", "env-key")
    settings = MoexMarketSettings(**market_data_yaml_overrides())
    assert settings.algopack_api_key == "env-key"


def test_algopack_client_requires_api_key(monkeypatch):
    from moex_market.config import MoexMarketSettings

    monkeypatch.setattr(
        "moex_market.algopack_client.settings",
        MoexMarketSettings(algopack_api_key=None, _env_file=None),
    )
    with pytest.raises(ValueError, match="API key"):
        AlgopackClient(api_key="")
