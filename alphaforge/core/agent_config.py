from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class AgentLoopConfig:
    mode: str = "mock"
    stage: str = "stage_1_dev"
    cycle_interval_seconds: int = 10
    max_cycles: Optional[int] = None
    base_position_fraction: float = 0.10
    max_position_size: float = 0.20
    max_total_exposure: float = 0.85
    min_reward_risk: float = 1.5
    turnover_target_rub: float = 10_000_000
