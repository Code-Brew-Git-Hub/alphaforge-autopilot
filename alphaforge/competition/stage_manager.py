from __future__ import annotations

from alphaforge.core.schemas import CompetitionStage, StagePolicy


class CompetitionStageManager:
    def __init__(self, stage: CompetitionStage | str = CompetitionStage.STAGE_1_DEV) -> None:
        self.stage = CompetitionStage(stage)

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
