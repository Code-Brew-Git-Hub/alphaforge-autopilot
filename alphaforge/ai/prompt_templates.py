from __future__ import annotations


def decision_explanation_prompt(decision_payload: dict) -> str:
    return (
        "Ты аналитик AlphaForge. Кратко объясни торговое решение на русском. "
        "Не давай новых торговых команд, только объясни уже принятое решение.\n"
        f"Данные решения: {decision_payload}"
    )


def post_trade_review_prompt(trade_payload: dict) -> str:
    return (
        "Сделай краткий post-trade review на русском. "
        "Выдели: гипотеза, результат, ошибка/успех, что можно улучшить в параметрах.\n"
        f"Данные сделки: {trade_payload}"
    )
