from __future__ import annotations

from alphaforge.ai.context_builder import build_trading_context
from alphaforge.core.schemas import PortfolioState, RiskMode, TurnoverState
from alphaforge.market.algopack_feed import fetch_algopack_for_symbols


def test_build_trading_context_includes_algopack_metrics():
    ctx = build_trading_context(
        portfolio=PortfolioState(cash=100_000, total_value=100_000),
        opportunities=[],
        council_decisions=[],
        latest_prices={"SBER": 250.0},
        allowed_symbols=["SBER"],
        risk_mode=RiskMode.NORMAL,
        daily_drawdown=0.0,
        portfolio_heat=10.0,
        turnover_state=TurnoverState(target_rub=1_000_000, current_rub=0),
        algopack_by_symbol={
            "SBER": {
                "trade_disbalance": 0.15,
                "buy_value_share": 0.58,
                "ob_imbalance_vol": 0.05,
            }
        },
    )
    assert ctx["algopack_metrics"]["SBER"]["trade_disbalance"] == 0.15


def test_fetch_algopack_for_symbols_without_key(monkeypatch):
    import moex_market.data_provider as dp
    from moex_market.config import MoexMarketSettings

    monkeypatch.setattr(dp, "_warned_iss_fallback", True)
    monkeypatch.setattr(
        "moex_market.data_provider.settings",
        MoexMarketSettings(data_source="auto", algopack_api_key=None, _env_file=None),
    )
    assert fetch_algopack_for_symbols(["SBER"]) == {}
