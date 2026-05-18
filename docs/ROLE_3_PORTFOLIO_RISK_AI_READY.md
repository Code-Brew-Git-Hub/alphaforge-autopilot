# Роль 3 — Portfolio / Risk / Competition / Memory / AI Compliance

Эта версия проекта уже содержит рабочую базовую реализацию зоны роли 3.

## Что реализовано

### Portfolio
- `PortfolioBrain`
- `PositionSizer`
- `AdaptiveCapitalAllocator`
- `AdaptiveRiskBudget`
- `WhatIfPortfolioSimulator`
- `PortfolioHeatMeter`
- `OpportunityRotation`
- `CorrelationGuard`
- `RebalancingEngine`

### Risk
- `RiskConstitutionLoader`
- `RiskFirewall`
- `OvertradingGuard`
- `DrawdownGovernor`
- `EmergencyCaptain`
- `KillSwitchPolicy`
- `ProfitLockEngine`
- `ProfitProtectionMode`
- `SmartExitEngine`
- `SignalDecayMonitor`
- `SignalQualityDecay`

### Competition
- `CompetitionStageManager`
- `CompetitionRuleGuard`
- `TurnoverGovernor`
- `ScoringTracker`
- `LeaderboardStrategy`

### Memory
- `AdaptiveTradingMemory`
- `ShadowPortfolio`
- `MissedOpportunityAnalyzer`
- `RegretMinimizationEngine`
- `TradeJournal`
- `TradeReplay`

### AI / Compliance
- `LLMProviderRouter`
- `PolzaClient`
- `OpenRouterClient`
- `LLMBudgetGuard`
- `JSONValidator`
- `NoLLMFallback`
- `AIAnalyst`
- `PostTradeReflection`
- `DailyMissionPlanner`
- `MistakePatternDetector`
- `ModelRegistry`
- `ModelComplianceChecker`
- `AIAuditLog`
- `RuleComplianceService`
- `ReproducibilityService`

## Что уже интегрировано в Agent Loop

`AgentLoop` теперь использует:

- `PortfolioBrain`
- `RiskFirewall`
- `TurnoverGovernor`
- `ScoringTracker`
- `CompetitionStageManager`
- `CompetitionRuleGuard`

Это значит, что mock pipeline уже проходит через базовые portfolio/risk/competition проверки.

## Проверка

```bash
python scripts/smoke_test.py
python run_agent.py --mode mock --cycles 3 --interval 0
python -m pytest -q
```

## Регламент хакатона

В этой роли особенно важно:

- не допускать ручного/удалённого управления портфелем на автономном этапе;
- контролировать оборот больше 10 млн ₽ без искусственного накручивания;
- хранить state/logs/trace в `/data` в боевом режиме;
- не давать LLM прямой доступ к торговым решениям;
- логировать все LLM-вызовы;
- не использовать модели/технологии без коммерчески допустимой лицензии;
- сохранять Decision Trace и Trade Black Box для экспертной проверки.
