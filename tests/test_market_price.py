from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.ai.trading_advisor import LLMTradingAdvisor
from alphaforge.core.schemas import Candle, PortfolioState, TradeAction
from alphaforge.market.external_candles import enrich_snapshot_with_iss_candles
from alphaforge.market.market_price import (
    ARENAGO_PLACEHOLDER_PRICE,
    conservative_market_price,
    should_replace_broker_price,
)
from alphaforge.core.schemas import Instrument, MarketSnapshot
from moex_market.models import CandleBar


def test_should_replace_arenago_stub():
    assert should_replace_broker_price(ARENAGO_PLACEHOLDER_PRICE, 541.3) is True
    assert should_replace_broker_price(250.0, 255.0) is False
    assert should_replace_broker_price(100.0, 110.0) is False


def test_conservative_market_price_uses_higher_close():
    candles = {
        "PIKK": [
            Candle(
                symbol="PIKK",
                timestamp=datetime(2026, 5, 26, tzinfo=timezone.utc),
                open=540,
                high=542,
                low=539,
                close=541.3,
                volume=1,
            )
        ]
    }
    px = conservative_market_price("PIKK", {"PIKK": 100.0}, candles)
    assert px == 541.3


def test_llm_cap_uses_conservative_price():
    portfolio = PortfolioState(cash=1_000_000, total_value=1_000_000, positions=[])
    candles = {
        "PIKK": [
            Candle(
                symbol="PIKK",
                timestamp=datetime(2026, 5, 26, tzinfo=timezone.utc),
                open=540,
                high=542,
                low=539,
                close=541.3,
                volume=1,
            )
        ]
    }
    capped = LLMTradingAdvisor._cap_buy_quantity(
        959,
        conservative_market_price("PIKK", {"PIKK": 100.0}, candles),
        portfolio,
        max_position_size=0.20,
    )
    assert capped == 369


class _FakeClient:
    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]:
        close = 541.3 if secid == "PIKK" else 250.0
        return [
            CandleBar(
                begin=datetime(2026, 5, 20 + i, tzinfo=timezone.utc),
                open=close,
                high=close,
                low=close,
                close=close,
                volume=1000.0,
            )
            for i in range(10)
        ]


def test_enrich_overrides_arenago_stub_price(monkeypatch):
    snapshot = MarketSnapshot(
        cycle_id="c1",
        instruments=[Instrument(symbol="PIKK", name="PIKK", sector="real_estate")],
        latest_prices={"PIKK": ARENAGO_PLACEHOLDER_PRICE},
        candles={"PIKK": []},
        source="arenago",
    )
    monkeypatch.setattr(
        "alphaforge.market.external_candles.build_market_client",
        lambda _src: _FakeClient(),
    )
    enriched = enrich_snapshot_with_iss_candles(snapshot, data_source="iss")
    assert enriched.latest_prices["PIKK"] == 541.3
