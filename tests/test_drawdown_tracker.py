import pytest

from alphaforge.portfolio.drawdown_tracker import DrawdownTracker


def test_drawdown_tracker_daily_and_roundtrip():
    tracker = DrawdownTracker()
    daily, _ = tracker.update(1_000_000)
    assert daily == 0.0
    daily, total = tracker.update(950_000)
    assert daily == pytest.approx(-0.05)
    assert total == pytest.approx(-0.05)

    restored = DrawdownTracker.from_dict(tracker.to_dict())
    daily2, _ = restored.update(940_000)
    assert daily2 == pytest.approx(-0.06, rel=1e-3)
