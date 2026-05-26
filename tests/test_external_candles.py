from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.core.schemas import Candle, Instrument, MarketSnapshot
from alphaforge.market.external_candles import enrich_snapshot_with_iss_candles
from moex_market.models import CandleBar


class _FakeClient:
    def fetch_candles(self, secid: str, limit: int | None = None) -> list[CandleBar]:
        n = limit or 30
        base = 100.0 + hash(secid) % 50
        bars: list[CandleBar] = []
        for i in range(n):
            close = base + i * 0.5
            bars.append(
                CandleBar(
                    begin=datetime(2026, 5, 1, 10, i, tzinfo=timezone.utc),
                    open=close - 0.2,
                    high=close + 0.3,
                    low=close - 0.3,
                    close=close,
                    volume=1000.0 + i,
                )
            )
        return bars


def test_enrich_replaces_sparse_arenago_candles(monkeypatch):
    snapshot = MarketSnapshot(
        cycle_id="c1",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        latest_prices={"SBER": 250.0},
        candles={
            "SBER": [
                Candle(
                    symbol="SBER",
                    timestamp=datetime(2026, 5, 26, 10, 0, tzinfo=timezone.utc),
                    open=250,
                    high=250,
                    low=250,
                    close=250,
                    volume=1,
                )
            ],
        },
        source="arenago",
    )

    monkeypatch.setattr(
        "alphaforge.market.external_candles.build_market_client",
        lambda _src: _FakeClient(),
    )
    enriched = enrich_snapshot_with_iss_candles(snapshot, lookback=30, data_source="iss")
    assert len(enriched.candles["SBER"]) >= 6
    assert enriched.latest_prices["SBER"] == 250.0
    assert "iss_candles" in enriched.source


def test_enrich_replaces_arenago_even_with_many_flat_bars(monkeypatch):
    flat = [
        Candle(
            symbol="SBER",
            timestamp=datetime(2026, 5, 26, 10, i, tzinfo=timezone.utc),
            open=250,
            high=250,
            low=250,
            close=250,
            volume=100,
        )
        for i in range(20)
    ]
    snapshot = MarketSnapshot(
        cycle_id="c1",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        latest_prices={"SBER": 251.0},
        candles={"SBER": flat},
        source="arenago",
    )
    monkeypatch.setattr(
        "alphaforge.market.external_candles.build_market_client",
        lambda _src: _FakeClient(),
    )
    enriched = enrich_snapshot_with_iss_candles(snapshot, data_source="iss")
    assert len(enriched.candles["SBER"]) >= 30
    assert enriched.latest_prices["SBER"] == 251.0
    assert "iss_candles" in enriched.source


def test_enrich_skips_mock():
    snapshot = MarketSnapshot(
        cycle_id="c1",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        latest_prices={"SBER": 100.0},
        candles={"SBER": []},
        source="mock",
    )
    out = enrich_snapshot_with_iss_candles(snapshot)
    assert out is snapshot
