from __future__ import annotations

import json

import httpx

from alphaforge.brokers.arenago import ArenaGoBroker
from alphaforge.core.schemas import Instrument, OrderRequest, OrderSide, OrderStatus


def test_arenago_submit_order_success():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/submit_order":
            payload = json.loads(request.content.decode("utf-8")) if request.content else {}
            assert payload["direction"] == "B"
            assert payload["secid"] == "SBER"
            assert payload["bot"] == "AlphaForge"
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "message": "ok",
                    "order_value": 200.0,
                    "price": 100.0,
                    "quantity": 2,
                    "remaining_cash": 900.0,
                },
            )
        return httpx.Response(404, json={"error": "not found"})

    broker = ArenaGoBroker(
        api_key="test-token",
        api_base_url="https://arenago.ru",
        bot="AlphaForge",
        portfolio="AlphaForge",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        http_transport=httpx.MockTransport(handler),
    )
    result = broker.place_order(
        OrderRequest(symbol="SBER", side=OrderSide.BUY, quantity=2, reason="test"),
    )
    assert result.status == OrderStatus.FILLED
    assert result.filled_quantity == 2
    assert result.avg_fill_price == 100.0


def test_arenago_submit_order_error_json():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": "ERROR: MARKET CLOSED"})

    broker = ArenaGoBroker(
        api_key="test-token",
        bot="AlphaForge",
        portfolio="AlphaForge",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        http_transport=httpx.MockTransport(handler),
    )
    result = broker.place_order(OrderRequest(symbol="SBER", side=OrderSide.BUY, quantity=1, reason="x"))
    assert result.status == OrderStatus.REJECTED
    assert "MARKET CLOSED" in result.message


def test_arenago_portfolio_and_market_data():
    trades = [
        {
            "tradedate": "2026-05-18",
            "tradetime": "10:00:00",
            "direction": "B",
            "secid": "SBER",
            "quantity": 1,
            "price": 250.0,
            "bot": "AlphaForge",
        }
    ]
    positions = [{"secid": "SBER", "position": 1, "average_price": 250.0, "bot": "AlphaForge"}]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/bots":
            return httpx.Response(200, json=[{"name": "AlphaForge", "cash_balance": 1_000_000.0}])
        if path.startswith("/api/positions/"):
            return httpx.Response(200, json=positions)
        if path.startswith("/api/trades/"):
            return httpx.Response(200, json=trades)
        return httpx.Response(404, json={"error": "unexpected"})

    broker = ArenaGoBroker(
        api_key="test-token",
        bot="AlphaForge",
        portfolio="AlphaForge",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        http_transport=httpx.MockTransport(handler),
    )
    snap = broker.get_market_data("c1")
    assert snap.latest_prices["SBER"] == 250.0
    pf = broker.get_portfolio()
    assert pf.cash == 1_000_000.0
    assert pf.positions and pf.positions[0].quantity == 1
    assert pf.positions[0].pnl == 0.0


def test_arenago_portfolio_marks_loss_from_latest_trade():
    trades = [
        {
            "tradedate": "2026-05-18",
            "tradetime": "10:00:00",
            "direction": "B",
            "secid": "SBER",
            "quantity": 10,
            "price": 250.0,
            "bot": "AlphaForge",
        },
        {
            "tradedate": "2026-05-18",
            "tradetime": "11:00:00",
            "direction": "S",
            "secid": "SBER",
            "quantity": 1,
            "price": 240.0,
            "bot": "Other",
        },
    ]
    positions = [{"secid": "SBER", "position": 10, "average_price": 250.0, "bot": "AlphaForge"}]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/bots":
            return httpx.Response(200, json=[{"name": "AlphaForge", "cash_balance": 100.0}])
        if path.startswith("/api/positions/"):
            return httpx.Response(200, json=positions)
        if path.startswith("/api/trades/"):
            return httpx.Response(200, json=trades)
        return httpx.Response(404, json={"error": "unexpected"})

    broker = ArenaGoBroker(
        api_key="test-token",
        bot="AlphaForge",
        portfolio="AlphaForge",
        instruments=[Instrument(symbol="SBER", name="Sber", sector="banks")],
        http_transport=httpx.MockTransport(handler),
    )
    pf = broker.get_portfolio()
    assert pf.positions[0].market_price == 240.0
    assert pf.positions[0].pnl == -100.0
