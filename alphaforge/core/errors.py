class AlphaForgeError(Exception):
    """Base project exception."""


class BrokerError(AlphaForgeError):
    """Broker adapter failed."""


class RiskRejectedError(AlphaForgeError):
    """Risk firewall rejected a trade."""


class StorageError(AlphaForgeError):
    """Storage operation failed."""
