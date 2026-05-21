from __future__ import annotations

from datetime import datetime, timezone

from alphaforge.core.schemas import CompetitionStage, StagePolicy

_STAGE_DEADLINES = {
    CompetitionStage.STAGE_1_DEV: datetime(2026, 5, 27, 12, 0, tzinfo=timezone.utc),
    CompetitionStage.STAGE_2_AUTONOMOUS: datetime(2026, 6, 10, 12, 0, tzinfo=timezone.utc),
    CompetitionStage.STAGE_3_REVIEW: datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc),
}


class CompetitionStageManager:
    def __init__(self, stage: CompetitionStage | str = CompetitionStage.STAGE_1_DEV) -> None:
        self.stage = CompetitionStage(stage)

    def days_left(self, as_of: datetime | None = None) -> float:
        as_of = as_of or datetime.now(timezone.utc)
        deadline = _STAGE_DEADLINES.get(self.stage)
        if deadline is None:
            return 14.0
        delta = (deadline - as_of).total_seconds() / 86400.0
        return max(1.0, delta)

    def policy(self) -> StagePolicy:
        if self.stage == CompetitionStage.STAGE_2_AUTONOMOUS:
            return StagePolicy(
                stage=self.stage,
                manual_override_allowed=False,
                remote_portfolio_control_allowed=False,
                dashboard_read_only=True,
                reason="Stage 2: автономное тестирование, ручное/удалённое управление запрещено",
            )
        if self.stage == CompetitionStage.STAGE_3_REVIEW:
            return StagePolicy(
                stage=self.stage,
                manual_override_allowed=False,
                remote_portfolio_control_allowed=False,
                dashboard_read_only=True,
                reason="Stage 3: проверка и экспертная оценка",
            )
        return StagePolicy(
            stage=self.stage,
            manual_override_allowed=True,
            remote_portfolio_control_allowed=True,
            dashboard_read_only=False,
            reason="Stage 1: разработка и первые торги",
        )
