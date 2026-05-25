from __future__ import annotations

import logging
from time import monotonic
from typing import Callable

from alphaforge.core.schemas import LLMBudgetState

logger = logging.getLogger(__name__)

BalanceFetcher = Callable[[], tuple[float | None, str | None]]


class LLMBudgetGuard:
    """Gate LLM calls on Polza account balance when a fetcher is configured."""

    def __init__(
        self,
        budget_limit_rub: float = 6000.0,
        *,
        balance_fetcher: BalanceFetcher | None = None,
        balance_refresh_seconds: float = 30.0,
        min_balance_rub: float = 1.0,
    ) -> None:
        self.fallback_limit_rub = budget_limit_rub
        self.balance_fetcher = balance_fetcher
        self.balance_refresh_seconds = max(1.0, balance_refresh_seconds)
        self.min_balance_rub = max(0.0, min_balance_rub)
        self.state = LLMBudgetState(budget_limit_rub=budget_limit_rub, remaining_rub=budget_limit_rub)
        self._cached_balance: float | None = None
        self._cached_at: float = 0.0
        self._spent_fallback = 0.0

    def _refresh_balance(self, *, force: bool = False) -> tuple[float | None, str | None]:
        if self.balance_fetcher is None:
            return None, "balance fetcher not configured"
        now = monotonic()
        if (
            not force
            and self._cached_balance is not None
            and (now - self._cached_at) < self.balance_refresh_seconds
        ):
            return self._cached_balance, None
        balance, err = self.balance_fetcher()
        if balance is not None:
            self._cached_balance = balance
            self._cached_at = now
            return balance, None
        if err:
            logger.warning("Polza balance fetch failed: %s", err)
        return None, err

    def current_balance_rub(self, *, force: bool = False) -> float | None:
        balance, _ = self._refresh_balance(force=force)
        return balance

    def can_call(self, estimated_cost_rub: float = 1.0) -> LLMBudgetState:
        required = max(estimated_cost_rub, self.min_balance_rub)
        balance, err = self._refresh_balance()
        if balance is not None:
            self.state.budget_limit_rub = balance
            self.state.remaining_rub = balance
            self.state.spent_rub = 0.0
            allow = balance >= required
            self.state.allow_call = allow
            self.state.reason = (
                "PASS"
                if allow
                else f"Polza balance {balance:.2f} RUB below required {required:.2f} RUB"
            )
            return self.state

        remaining = self.fallback_limit_rub - self._spent_fallback
        self.state.budget_limit_rub = self.fallback_limit_rub
        self.state.remaining_rub = max(0.0, remaining)
        self.state.spent_rub = self._spent_fallback
        allow = remaining >= required
        self.state.allow_call = allow
        if allow:
            suffix = f" (Polza balance unavailable: {err})" if err else ""
            self.state.reason = f"PASS — estimated fallback budget{suffix}"
        else:
            self.state.reason = "LLM budget exhausted (fallback estimate; Polza balance unavailable)"
        return self.state

    def record(self, actual_cost_rub: float) -> LLMBudgetState:
        self.state.calls_count += 1
        if self.balance_fetcher is not None:
            balance, _ = self._refresh_balance(force=True)
            if balance is not None:
                return self.can_call(0.0)
        self._spent_fallback += max(0.0, actual_cost_rub)
        return self.can_call(0.0)
