# Reproducibility

- All configs live in `configs/`.
- All persistent state is stored in `/data` in production.
- Every agent cycle writes a `DecisionTrace` JSONL record.
- LLM usage must be logged in AI Audit Log once implemented.
- Broker-specific payloads stay inside broker adapters.
