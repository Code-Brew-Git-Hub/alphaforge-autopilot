from __future__ import annotations

import os
from typing import List

from alphaforge.brokers.base import BrokerAdapter
from alphaforge.core.errors import BrokerError
from alphaforge.core.schemas import Instrument, MarketSnapshot, OrderRequest, OrderResult, PortfolioState


class ArenaGoBroker(BrokerAdapter):
    """ArenaGo adapter placeholder.

    Official API details should be implemented only in this file. The trading core
    must not depend on ArenaGo-specific payloads.
    """

    def __init__(self, api_key_env: str = "SANDBOX_API_KEY") -> None:
        self.api_key_env = api_key_env
        self.api_key = os.getenv(api_key_env)
        if not self.api_key:
            raise BrokerError(f"Missing ArenaGo API key env variable: {api_key_env}")

    def get_universe(self) -> List[Instrument]:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")

    def get_market_data(self, cycle_id: str) -> MarketSnapshot:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")

    def get_portfolio(self) -> PortfolioState:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")

    def place_order(self, order: OrderRequest) -> OrderResult:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")

    def get_order_status(self, broker_order_id: str) -> OrderResult:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")

    def cancel_order(self, broker_order_id: str) -> OrderResult:
        raise BrokerError("ArenaGo API is not implemented yet. Use mock/paper until docs are available.")
