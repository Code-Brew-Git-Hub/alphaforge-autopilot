from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.errors import BrokerError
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
    utc_now,
)

logger = logging.getLogger(__name__)

MSK = timezone(timedelta(hours=3))


class ArenaGoBroker(BrokerAdapter):
    """ArenaGo sandbox/live adapter. All HTTP and payload details stay in this module."""

    def __init__(
        self,
        *,
        api_key_env: str = "SANDBOX_API_KEY",
        api_key: Optional[str] = None,
        api_base_url: str = "https://arenago.ru",
        bot: str,
        portfolio: str,
        instruments: List[Instrument],
        timeout_seconds: float = 15.0,
        max_retries: int = 4,
        retry_backoff_seconds: float = 1.5,
        http_transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key_env = api_key_env
        self.api_key = api_key or os.getenv(api_key_env)
        if not self.api_key:
            raise BrokerError(f"Missing ArenaGo API key env variable: {api_key_env}")
        self.base_url = api_base_url.rstrip("/")
        self.bot = bot
        self.portfolio = portfolio
        self.instruments = list(instruments)
        self._symbols = {i.symbol for i in self.instruments}
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(1, max_retries)
        self.retry_backoff_seconds = retry_backoff_seconds
        self._http_transport = http_transport
        self._order_cache: Dict[str, OrderResult] = {}

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": self.api_key,
        }

    def _should_retry(self, exc: BaseException, response: Optional[httpx.Response]) -> bool:
        if isinstance(exc, (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout)):
            return True
        if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
            return exc.response.status_code >= 500
        if response is not None and response.status_code >= 500:
            return True
        return False

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
    ) -> httpx.Response:
        url = f"{self.base_url}{path}"
        last_exc: BaseException | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout_seconds, transport=self._http_transport) as client:
                    response = client.request(
                        method,
                        url,
                        headers=self._headers(),
                        json=json_body,
                    )
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"server error {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                return response
            except BaseException as exc:
                last_exc = exc
                response = getattr(exc, "response", None)
                if not self._should_retry(exc, response) or attempt >= self.max_retries:
                    raise
                sleep_for = self.retry_backoff_seconds * (2 ** (attempt - 1))
                sleep_for += random.uniform(0, 0.25 * sleep_for)
                logger.warning(
                    "ArenaGo request retry path=%s attempt=%s/%s sleep=%.2fs err=%s",
                    path,
                    attempt,
                    self.max_retries,
                    sleep_for,
                    exc,
                )
                time.sleep(sleep_for)
        raise BrokerError(f"ArenaGo request failed after retries: {url}") from last_exc

    def _parse_json(self, response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as exc:
            raise BrokerError(f"Invalid JSON from ArenaGo (status {response.status_code})") from exc

    def get_universe(self) -> List[Instrument]:
        return list(self.instruments)

    def _fetch_bots(self) -> List[dict[str, Any]]:
        response = self._request("GET", "/api/bots")
        data = self._parse_json(response)
        if not isinstance(data, list):
            raise BrokerError("Unexpected /api/bots payload: expected a list")
        return data

    def _cash_for_bot(self) -> float:
        bots = self._fetch_bots()
        for row in bots:
            if row.get("name") == self.bot:
                return float(row.get("cash_balance", 0.0))
        raise BrokerError(f"Bot '{self.bot}' not found in /api/bots response")

    def _fetch_positions_raw(self) -> List[dict[str, Any]]:
        response = self._request("GET", f"/api/positions/{self.portfolio}")
        data = self._parse_json(response)
        if not isinstance(data, list):
            raise BrokerError("Unexpected /api/positions payload: expected a list")
        return data

    def _fetch_trades_raw(self) -> List[dict[str, Any]]:
        response = self._request("GET", f"/api/trades/{self.portfolio}")
        data = self._parse_json(response)
        if not isinstance(data, list):
            raise BrokerError("Unexpected /api/trades payload: expected a list")
        return data

    def _latest_trade_prices(self, trades: List[dict[str, Any]]) -> Dict[str, float]:
        """Last trade price per symbol (portfolio-wide), for mark-to-market."""
        latest: Dict[str, float] = {}
        by_symbol: Dict[str, List[dict[str, Any]]] = {}
        for row in trades:
            sym = str(row.get("secid", "")).upper()
            if sym:
                by_symbol.setdefault(sym, []).append(row)
        for sym, series in by_symbol.items():
            if not series:
                continue
            last_row = max(series, key=self._parse_trade_dt)
            price = float(last_row.get("price") or 0.0)
            if price > 0:
                latest[sym] = price
        return latest

    @staticmethod
    def _parse_trade_dt(row: dict[str, Any]) -> datetime:
        d = str(row.get("tradedate", ""))
        t = str(row.get("tradetime", ""))
        try:
            if "T" in t:
                return datetime.fromisoformat(t.replace("Z", "+00:00"))
            if d and t:
                naive = datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M:%S")
                return naive.replace(tzinfo=MSK)
        except ValueError:
            pass
        return utc_now()

    def get_market_data(self, cycle_id: str) -> MarketSnapshot:
        trades = self._fetch_trades_raw()
        positions = self._fetch_positions_raw()
        latest: Dict[str, float] = {}
        for row in positions:
            secid = str(row.get("secid", "")).upper()
            if secid:
                latest[secid] = float(row.get("average_price") or 0.0)
        by_symbol: Dict[str, List[dict[str, Any]]] = {}
        for row in trades:
            sym = str(row.get("secid", "")).upper()
            if not sym:
                continue
            by_symbol.setdefault(sym, []).append(row)
        candles: Dict[str, List[Candle]] = {}
        now = utc_now()
        for instrument in self.instruments:
            symbol = instrument.symbol
            series = by_symbol.get(symbol, [])
            series_sorted = sorted(series, key=self._parse_trade_dt)[-30:]
            if series_sorted:
                last_price = float(series_sorted[-1].get("price") or latest.get(symbol, 0.0))
                if last_price > 0:
                    latest[symbol] = last_price
                rows_for_bars = series_sorted[-20:]
                bar: List[Candle] = []
                prev_close = float(rows_for_bars[0].get("price") or 0.0) or float(latest.get(symbol) or 0.0)
                for idx, row in enumerate(rows_for_bars):
                    close = float(row.get("price") or 0.0)
                    if close <= 0:
                        close = prev_close
                    open_ = prev_close
                    high = max(open_, close) * 1.002
                    low = min(open_, close) * 0.998
                    ts = now - timedelta(minutes=len(rows_for_bars) - idx)
                    bar.append(
                        Candle(
                            symbol=symbol,
                            timestamp=ts,
                            open=round(open_, 4),
                            high=round(high, 4),
                            low=round(low, 4),
                            close=round(close, 4),
                            volume=float(row.get("quantity", 1) or 1),
                        )
                    )
                    prev_close = close
                candles[symbol] = bar
            else:
                px = float(latest.get(symbol) or 0.0)
                if px > 0:
                    latest.setdefault(symbol, px)
                    flat: List[Candle] = []
                    for offset in range(20, 0, -1):
                        close = px
                        flat.append(
                            Candle(
                                symbol=symbol,
                                timestamp=now - timedelta(minutes=offset),
                                open=round(close, 4),
                                high=round(close * 1.001, 4),
                                low=round(close * 0.999, 4),
                                close=round(close, 4),
                                volume=100_000.0,
                            )
                        )
                    candles[symbol] = flat
                else:
                    candles[symbol] = []
        for instrument in self.instruments:
            latest.setdefault(instrument.symbol, 0.0)
        return MarketSnapshot(
            cycle_id=cycle_id,
            instruments=self.instruments,
            latest_prices=latest,
            candles=candles,
            source="arenago",
        )

    def get_portfolio(self) -> PortfolioState:
        cash = self._cash_for_bot()
        rows = self._fetch_positions_raw()
        trades = self._fetch_trades_raw()
        latest_prices = self._latest_trade_prices(trades)
        positions: List[Position] = []
        total_positions = 0.0
        for row in rows:
            row_bot = str(row.get("bot") or "")
            if row_bot and row_bot != self.bot:
                continue
            symbol = str(row.get("secid", "")).upper()
            if symbol not in self._symbols:
                continue
            qty = int(float(row.get("position", 0) or 0))
            if qty == 0:
                continue
            avg = float(row.get("average_price") or 0.0)
            market = float(latest_prices.get(symbol) or avg)
            if market <= 0:
                market = avg
            value = qty * market
            pnl = round((market - avg) * qty, 2) if avg > 0 else 0.0
            total_positions += value
            positions.append(
                Position(
                    symbol=symbol,
                    quantity=qty,
                    avg_price=avg,
                    market_price=market,
                    pnl=pnl,
                    weight=0.0,
                )
            )
        total_value = cash + total_positions
        if total_value > 0:
            positions = [
                p.model_copy(
                    update={"weight": round((p.quantity * p.market_price) / total_value, 4)}
                )
                for p in positions
            ]
        return PortfolioState(
            cash=round(cash, 2),
            total_value=round(total_value, 2),
            positions=positions,
        )

    @staticmethod
    def _direction_for_side(side: OrderSide) -> str:
        if side == OrderSide.BUY:
            return "B"
        if side == OrderSide.SELL:
            return "S"
        raise BrokerError(f"Unsupported order side for ArenaGo: {side}")

    def place_order(self, order: OrderRequest) -> OrderResult:
        if order.symbol.upper() not in self._symbols:
            return OrderResult(
                client_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.REJECTED,
                message="symbol not in configured universe",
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
        payload = {
            "direction": self._direction_for_side(order.side),
            "secid": order.symbol.upper(),
            "quantity": int(order.quantity),
            "bot": self.bot,
        }
        response = self._request("POST", "/api/submit_order", json_body=payload)
        body = self._parse_json(response)
        if isinstance(body, dict) and body.get("error"):
            msg = str(body["error"])
            status = OrderStatus.REJECTED
            if "MARKET CLOSED" in msg.upper():
                status = OrderStatus.REJECTED
            logger.warning(
                "ArenaGo rejected order %s %s x%s: %s",
                order.side,
                order.symbol,
                order.quantity,
                msg,
            )
            return OrderResult(
                client_order_id=order.client_order_id,
                broker_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=status,
                message=msg,
            )
        if response.status_code >= 400:
            logger.warning(
                "ArenaGo HTTP %s for order %s %s x%s: %s",
                response.status_code,
                order.side,
                order.symbol,
                order.quantity,
                body,
            )
            return OrderResult(
                client_order_id=order.client_order_id,
                broker_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.FAILED,
                message=f"HTTP {response.status_code}: {body}",
            )
        if not isinstance(body, dict) or not body.get("success"):
            return OrderResult(
                client_order_id=order.client_order_id,
                broker_order_id=order.client_order_id,
                symbol=order.symbol,
                side=order.side,
                requested_quantity=order.quantity,
                status=OrderStatus.FAILED,
                message=str(body),
            )
        filled = int(body.get("quantity") or order.quantity)
        price = body.get("price")
        avg = float(price) if price is not None else None
        broker_id = f"{order.client_order_id}:{filled}:{avg or 0}"
        result = OrderResult(
            client_order_id=order.client_order_id,
            broker_order_id=broker_id,
            symbol=order.symbol,
            side=order.side,
            requested_quantity=order.quantity,
            filled_quantity=filled,
            avg_fill_price=avg,
            status=OrderStatus.PARTIALLY_FILLED if 0 < filled < order.quantity else OrderStatus.FILLED,
            message=str(body.get("message") or "arenago_ok"),
        )
        self._order_cache[result.client_order_id] = result
        if result.broker_order_id:
            self._order_cache[result.broker_order_id] = result
        return result

    def get_order_status(self, broker_order_id: str) -> OrderResult:
        cached = self._order_cache.get(broker_order_id)
        if cached:
            return cached
        return OrderResult(
            client_order_id=broker_order_id,
            broker_order_id=broker_order_id,
            symbol="UNKNOWN",
            side=OrderSide.BUY,
            requested_quantity=0,
            status=OrderStatus.FAILED,
            message="unknown broker order (ArenaGo has no status endpoint)",
        )

    def cancel_order(self, broker_order_id: str) -> OrderResult:
        base = self.get_order_status(broker_order_id)
        if base.status in {OrderStatus.FILLED, OrderStatus.REJECTED, OrderStatus.FAILED}:
            return base
        return base.model_copy(
            update={"status": OrderStatus.CANCELED, "message": "cancel not supported for ArenaGo market flow"}
        )
