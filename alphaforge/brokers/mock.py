from __future__ import annotations

import math
import random
from datetime import timedelta
from typing import Dict, List
from uuid import uuid4

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.clock import utc_now
from alphaforge.core.schemas import (
    Candle,
    Instrument,
    MarketSnapshot,
    OrderRequest,
    OrderResult,
    OrderSide,
    OrderStatus,
    PortfolioState,
    Position,
)


class MockBroker(BrokerAdapter):
    """Deterministic-ish mock broker for integration before ArenaGo API is ready."""

    def __init__(self, assets: List[dict], initial_cash: float = 1_000_000.0, seed: int = 42) -> None:
        self.random = random.Random(seed)
        self.instruments = [
            Instrument(
                symbol=item["symbol"],
                name=item.get("name", item["symbol"]),
                sector=item.get("sector", "unknown"),
            )
            for item in assets
        ]
        self.cash = float(initial_cash)
        self.positions: Dict[str, Position] = {}
        self.orders: Dict[str, OrderResult] = {}
        self.tick = 0
        self.base_prices = {
            instrument.symbol: 80.0 + idx * 17.5 + self.random.random() * 15
            for idx, instrument in enumerate(self.instruments)
        }
        self.latest_prices = dict(self.base_prices)

    def get_universe(self) -> List[Instrument]:
        return self.instruments

    def _price_for(self, symbol: str, step: int) -> float:
        base = self.base_prices[symbol]
        trend = 0.0008 * step * (1 if hash(symbol) % 2 == 0 else -0.3)
        wave = math.sin(step / 3 + (hash(symbol) % 7)) * 0.015
        noise = self.random.uniform(-0.006, 0.006)
        return round(max(1.0, base * (1 + trend + wave + noise)), 2)

    def get_market_data(self, cycle_id: str) -> MarketSnapshot:
        self.tick += 1
        now = utc_now()
        candles: Dict[str, List[Candle]] = {}
        latest: Dict[str, float] = {}
        for instrument in self.instruments:
            symbol = instrument.symbol
            series: List[Candle] = []
            previous = self.latest_prices.get(symbol, self.base_prices[symbol])
            for offset in range(20, 0, -1):
                step = self.tick - offset
                close = self._price_for(symbol, step)
                open_ = previous
                high = max(open_, close) * (1 + self.random.uniform(0.001, 0.01))
                low = min(open_, close) * (1 - self.random.uniform(0.001, 0.01))
                volume = 100_000 + abs(hash(symbol)) % 500_000 + self.random.randint(-20_000, 40_000)
                series.append(
                    Candle(
                        symbol=symbol,
                        timestamp=now - timedelta(minutes=offset),
                        open=round(open_, 2),
                        high=round(high, 2),
                        low=round(low, 2),
                        close=round(close, 2),
                        volume=max(1, volume),
                    )
                )
                previous = close
            latest[symbol] = series[-1].close
            candles[symbol] = series
        self.latest_prices = latest
        return MarketSnapshot(
            cycle_id=cycle_id,
            instruments=self.instruments,
            latest_prices=latest,
            candles=candles,
            source="mock",
        )

    def get_portfolio(self) -> PortfolioState:
        total_positions = 0.0
        updated_positions: List[Position] = []
        for symbol, position in self.positions.items():
            market_price = self.latest_prices.get(symbol, position.market_price or position.avg_price)
            value = position.quantity * market_price
            pnl = (market_price - position.avg_price) * position.quantity
            total_positions += value
            updated_positions.append(
                position.model_copy(
                    update={"market_price": market_price, "pnl": round(pnl, 2), "weight": 0.0}
                )
            )
        total_value = self.cash + total_positions
        final_positions = [
            p.model_copy(update={"weight": round((p.quantity * p.market_price) / total_value, 4) if total_value else 0.0})
            for p in updated_positions
        ]
        return PortfolioState(cash=round(self.cash, 2), total_value=round(total_value, 2), positions=final_positions)

    def place_order(self, order: OrderRequest) -> OrderResult:
        price = self.latest_prices.get(order.symbol)
        if price is None:
            return OrderResult(
                client_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.REJECTED,
                message="unknown symbol",
            )
        if order.quantity <= 0:
            return OrderResult(
                client_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.REJECTED,
                message="quantity must be positive",
            )
        if order.side == OrderSide.BUY:
            cost = price * order.quantity
            if cost > self.cash:
                result = OrderResult(
                    client_order_id=order.client_order_id,
                    symbol=order.symbol,
                    side=order.side,
                    requested_quantity=order.quantity,
                    status=OrderStatus.REJECTED,
                    message="insufficient cash",
                )
                self.orders[order.client_order_id] = result
                return result
            self.cash -= cost
            current = self.positions.get(order.symbol)
            if current:
                new_qty = current.quantity + order.quantity
                new_avg = ((current.avg_price * current.quantity) + cost) / new_qty
                self.positions[order.symbol] = current.model_copy(
                    update={"quantity": new_qty, "avg_price": round(new_avg, 4), "market_price": price}
                )
            else:
                self.positions[order.symbol] = Position(
                    symbol=order.symbol,
                    quantity=order.quantity,
                    avg_price=price,
                    market_price=price,
                )
        else:
            current = self.positions.get(order.symbol)
            if not current or current.quantity < order.quantity:
                result = OrderResult(
                    client_order_id=order.client_order_id,
                    symbol=order.symbol,
                    side=order.side,
                    requested_quantity=order.quantity,
                    status=OrderStatus.REJECTED,
                    message="insufficient position",
                )
                self.orders[order.client_order_id] = result
                return result
            self.cash += price * order.quantity
            new_qty = current.quantity - order.quantity
            if new_qty == 0:
                del self.positions[order.symbol]
            else:
                self.positions[order.symbol] = current.model_copy(update={"quantity": new_qty, "market_price": price})
        result = OrderResult(
            client_order_id=order.client_order_id,
            broker_order_id=str(uuid4()),
            symbol=order.symbol,
            side=order.side,
            requested_quantity=order.quantity,
            filled_quantity=order.quantity,
            avg_fill_price=price,
            status=OrderStatus.FILLED,
            message="mock fill",
        )
        self.orders[result.broker_order_id or result.client_order_id] = result
        return result

    def get_order_status(self, broker_order_id: str) -> OrderResult:
        result = self.orders.get(broker_order_id)
        if result is None:
            return OrderResult(
                client_order_id=broker_order_id,
                broker_order_id=broker_order_id,
                symbol="UNKNOWN",
                side=OrderSide.BUY,
                requested_quantity=0,
                status=OrderStatus.FAILED,
                message="order not found",
            )
        return result

    def cancel_order(self, broker_order_id: str) -> OrderResult:
        result = self.get_order_status(broker_order_id)
        if result.status in {OrderStatus.FILLED, OrderStatus.REJECTED, OrderStatus.FAILED}:
            return result
        canceled = result.model_copy(update={"status": OrderStatus.CANCELED, "message": "mock cancel"})
        self.orders[broker_order_id] = canceled
        return canceled
