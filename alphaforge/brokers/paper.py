from __future__ import annotations

from alphaforge.brokers.mock import MockBroker


class PaperBroker(MockBroker):
    """Paper broker reuses MockBroker until historical/paper simulation is extended."""
