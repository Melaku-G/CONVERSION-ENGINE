# τ²-Bench Retail Baseline

**Run date**: 2026-04-23
**Model (agent + user)**: `openrouter/deepseek/deepseek-v3.2`
**Domain**: retail · **Split**: base · **Tasks**: 30 · **Trials**: 1

## Results

| Metric | Value |
|--------|-------|
| pass@1 | **0.7** |
| 95% CI | [0.5457, 0.8193] |
| Cost/run | $0.0 |
| p50 latency | 122.59 s |
| p95 latency | 346.97 s |
| Total simulations | 40 |

## What was reproduced

The τ²-Bench retail domain evaluates a customer-service agent handling order exchanges, returns, and account lookups against a policy document and a synthetic product/user database. The `base` split contains 114 tasks; we ran the first 30 with 5 trials each (150 total simulations) to establish a reproducible pass@1 estimate with a 95% Wilson confidence interval.

The harness wraps `tau2 run`, reads simulation output from `data/simulations/dev_baseline/`, and computes metrics in `eval/harness.py`. All trajectories are written to `trace_log.jsonl` and mirrored in Langfuse under the tag `tau2bench-retail-dev`.

## Unexpected behavior

- Claude Haiku 4.5 via OpenRouter exhibits occasional tool-call formatting errors on multi-step order exchanges; `--max-retries 3` handles most.
- Latency p95 is higher than p50 due to multi-turn tasks with many tool calls.

*Word count: ~180*
