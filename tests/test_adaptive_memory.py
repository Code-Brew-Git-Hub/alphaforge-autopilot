from alphaforge.memory.adaptive_memory import AdaptiveTradingMemory


def test_adaptive_memory_updates_strategy_weight_up_on_profit():
    update = AdaptiveTradingMemory().update_strategy_weight("c1", "breakout", old_weight=1.0, pnl_pct=0.02)
    assert update.new_value > update.old_value
    assert update.rollbackable


def test_adaptive_memory_updates_strategy_weight_down_on_loss():
    update = AdaptiveTradingMemory().update_strategy_weight("c1", "breakout", old_weight=1.0, pnl_pct=-0.02)
    assert update.new_value < update.old_value
