from __future__ import annotations


def decision_explanation_prompt(decision_payload: dict) -> str:
    return (
        "Ты аналитик AlphaForge. Кратко объясни торговое решение на русском. "
        "Не давай новых торговых команд, только объясни уже принятое решение.\n"
        f"Данные решения: {decision_payload}"
    )


def trading_decision_prompt(context: dict) -> str:
    return (
        "Ты главный торговый агент AlphaForge на MOEX (ArenaGo). "
        "Алгоритмы уже посчитали возможности, council, риск и портфель — ниже JSON.\n"
        "Твоя задача: выбрать ОДНО действие на этот цикл.\n\n"
        "Правила:\n"
        "- Ответь ТОЛЬКО валидным JSON без markdown.\n"
        "- action: один из BUY, SELL, REDUCE, CLOSE, HOLD.\n"
        "- symbol: тикер из allowed_symbols или null для HOLD.\n"
        "- quantity: целое число лотов/штук (>0 для BUY/SELL/REDUCE/CLOSE).\n"
        "- reason: кратко по-русски, почему это решение.\n"
        "- confidence: 0..1.\n"
        "- Не выходи за allowed_symbols. Учитывай cash, blocked opportunities, risk_mode.\n"
        "- Если в контексте есть algopack_metrics (MOEX Super Candles): trade_disbalance "
        "(поток покупок/продаж), buy_value_share, ob_imbalance_vol, spread_bbo — "
        "сверяй с action_candidate и council; сильный дисбаланс в сторону сделки усиливает аргумент.\n"
        "- При risk_mode LOCKDOWN — только HOLD.\n"
        "- При NORMAL/OPPORTUNITY: если algorithm_recommendation.portfolio_brain_buy задан "
        "и тикер не blocked — предпочти BUY (quantity из подсказки или ~10% cash по цене).\n"
        "- HOLD, если нет сигнала council BUY и нет незаблокированной opportunity с action_candidate BUY.\n"
        "- Если в portfolio.positions у бумаги pnl_pct < -2.5% (убыток от avg_price) — предпочти SELL/CLOSE "
        "по этой позиции, особенно когда algorithm_recommendation.reduce_symbols её содержит.\n"
        "- Если pnl_pct >= +4% — можно TAKE_PROFIT / REDUCE (частичная фиксация) для реализации прибыли и оборота.\n\n"
        "Формат ответа:\n"
        '{"action":"HOLD","symbol":null,"quantity":0,"reason":"...","confidence":0.5}\n\n'
        f"Контекст:\n{context}"
    )


def post_trade_review_prompt(trade_payload: dict) -> str:
    return (
        "Сделай краткий post-trade review на русском. "
        "Выдели: гипотеза, результат, ошибка/успех, что можно улучшить в параметрах.\n"
        f"Данные сделки: {trade_payload}"
    )
