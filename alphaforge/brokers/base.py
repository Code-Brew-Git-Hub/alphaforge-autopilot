from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from alphaforge.core.schemas import (
    Instrument,
    MarketSnapshot,
    OrderRequest,
    OrderResult,
    PortfolioState,
)


class BrokerAdapter(ABC):
    """Broker boundary. Trading core must depend only on this interface."""

    @abstractmethod
    def get_universe(self) -> List[Instrument]:
        raise NotImplementedError

    @abstractmethod
    def get_market_data(self, cycle_id: str) -> MarketSnapshot:
        raise NotImplementedError

    @abstractmethod
    def get_portfolio(self) -> PortfolioState:
        raise NotImplementedError

    @abstractmethod
    def place_order(self, order: OrderRequest) -> OrderResult:
        raise NotImplementedError

    @abstractmethod
    def get_order_status(self, broker_order_id: str) -> OrderResult:
        raise NotImplementedError

    @abstractmethod
    def cancel_order(self, broker_order_id: str) -> OrderResult:
        raise NotImplementedError
