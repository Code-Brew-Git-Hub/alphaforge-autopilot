# role2_market (legacy bridge)

Основная реализация Role 2 перенесена в **`alphaforge/`**:

- `alphaforge/market/`
- `alphaforge/opportunities/`
- `alphaforge/strategies/`
- `alphaforge/role2_pipeline.py`

Этот пакет оставлен для обратной совместимости ранних экспериментов. Для хакатона используйте:

```bash
python scripts/run_role2_cycle.py
python run_agent.py --mode mock --cycles 1 --interval 0
```
