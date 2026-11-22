# Stage 3 Agent Evaluation

Date: 2026-11-22  
Mode: Offline only; OpenAI API calls were not made

## Evaluation method

The official OpenAI Agents SDK runner was exercised with a deterministic sequence model that returned mocked tool calls and structured model outputs. The SDK still performed its normal orchestration: argument-schema validation, function-tool execution, tool-result insertion, repeated model turns, structured-output parsing, lifecycle hooks, and turn limiting.

The tools executed the same Stage 2 analytical functions used by the production CLI against controlled synthetic SQLite fixtures. Expected numbers were independently asserted in tests.

## Required scenarios

| Scenario | Expected behavior |
|---|---|
| Compare OEE before/after LSS | Use `compare_lss_periods`; report observed differences without causality |
| Main unplanned downtime causes | Use `analyze_downtime` with exact `Unplanned` filter |
| Total downtime down, per-shift downtime up | Use normalized comparison and distinguish totals from exposure |
| Downtime by stop location | Use `analyze_stop_locations` and report frequency plus duration |
| Machine-level OEE request | State that only line-level shift OEE is available |
| NO PRODUCTION SCHEDULE interpretation | Identify it as planned and excluded from OEE, not mechanical failure |

The machine-level scenario intentionally requires no tool call because the data limitation is part of the agent's trusted instructions. The exact scenario catalog is stored in `evals/stage3_scenarios.json`.

## Mocked multi-step example

Question:

> Explain why total downtime decreased while downtime per shift increased.

Mocked model workflow using real SDK orchestration:

1. Select `compare_lss_periods`.
2. Inspect normalized and total metrics.
3. Select `analyze_downtime` by source stop type.
4. Produce a strict `AgentAnswer` object.

Controlled-fixture answer evidence:

- Total downtime: 60 minutes before versus 43 after.
- Downtime per shift: 30 minutes before versus 43 after.
- The distinction is exposure normalization; the answer does not infer an LSS causal effect.

The service replaced the model-supplied `tools_used` list with the tools actually executed and recorded two tool calls across three model turns.

## Reliability checks

- Invalid periods and dates are rejected by SDK/Pydantic schemas or deterministic analytics validation.
- Tool results are compact valid JSON envelopes.
- A thread-safe tool budget prevents additional analytical execution after the configured limit.
- Missing API credentials fail before model execution.
- Mocked OpenAI API errors become concise application errors.
- Affirmative unsupported statements such as “LSS caused OEE to improve” are rejected post-run.
- Negated limitations such as “the data cannot establish that LSS caused the difference” are accepted.
- All performance-above-one values and reported-OEE discrepancies remain available through tools.
- There is no arbitrary SQL or Python execution tool.

## Results

Full project suite: **26 passed** with deprecation warnings treated as errors.

Real-database tool reconciliation also passed without an LLM call:

- Average reported OEE: `0.5906967742` before and `0.6430287800` after, matching Stage 2.
- Top unplanned reason: `MANUAL BRICK HANDLING`, 214 events and 2,522.9 minutes.
- Top stop location: `EXTRUDER PRESS`, 366 events and 5,482.6 minutes.
- `NO PRODUCTION SCHEDULE`: 57 events and 4,180.7 minutes, classified as `Planned - Not included in OEE`.
- OEE component discrepancies above 0.001: 10; performance-above-one shifts: 11.
- Production trend tool reports all 105 OEE shifts and honors output truncation.

Live status: **not run**. `OPENAI_API_KEY` was absent, and no paid request was authorized. A guarded smoke script is available at `scripts/live_agent_smoke_test.py`; it refuses to run without `--confirm-paid-call`.
