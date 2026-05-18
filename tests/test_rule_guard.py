from alphaforge.competition.rule_guard import CompetitionRuleGuard
from alphaforge.competition.stage_manager import CompetitionStageManager
from alphaforge.core.schemas import CompetitionStage, TurnoverState


def test_stage2_blocks_remote_portfolio_control():
    policy = CompetitionStageManager(CompetitionStage.STAGE_2_AUTONOMOUS).policy()
    result = CompetitionRuleGuard().check(policy, TurnoverState(), uses_remote_portfolio_control=True, storage_root="/data")
    assert not result.compliant
    assert result.checks["remote_portfolio_control"] == "FAIL"


def test_stage2_allows_read_only_no_remote_control():
    policy = CompetitionStageManager(CompetitionStage.STAGE_2_AUTONOMOUS).policy()
    result = CompetitionRuleGuard().check(policy, TurnoverState(), uses_remote_portfolio_control=False, storage_root="/data")
    assert result.compliant
